"""Offline semantic regression controls and whole-pack FrameNet diagnostics."""

from __future__ import annotations

import argparse
import json
from collections import Counter

from linguistic_core import LinguisticCoreV2, RollUpStepV2


# Agent-reviewed controls. See README.md for sources and scope.
_SUMO = (
    ("appendectomy.01", "Surgery", True),
    ("repair.01", "Repairing", True),
    ("repair.01", "Surgery", False),
    ("repair.01", "Freezing", False),
    ("repair.01", "Melting", False),
    ("aftershock.01", "GeologicalProcess", True),
    ("rain.01", "NaturalProcess", True),
    ("rain.01", "GeologicalProcess", False),
    ("adore.01", "Melting", False),
    ("melt.01", "Melting", True),
    ("freeze.01", "Freezing", True),
    ("buy.01", "Buying", True),
    ("borrow.01", "Borrowing", True),
    ("borrow.01", "Buying", False),
)


def controls(core: LinguisticCoreV2) -> dict[str, bool]:
    checks = {}
    for pid, target, expected in _SUMO:
        found = any(p.propbank_id == pid for p in core.find_by_sumo(target))
        checks[f"{pid} {'includes' if expected else 'excludes'} {target}"] = (
            core.get_predicate(pid) is not None and found == expected
        )

    for pid, path, roles, dropped in (
        ("borrow.01", ("Borrowing", "Receiving"),
         {"borrower": "Recipient", "loaner": "Donor", "thing_borrowed": "Theme"}, ("collateral",)),
        ("lend.01", ("Lending", "Giving"),
         {"lent_to": "Recipient", "lender": "Donor", "thing_lent": "Theme"}, ()),
    ):
        checks[f"{pid} via {' -> '.join(path)}"] = any(
            s.frame_path == path and s.mapped_roles == roles and s.dropped_roles == dropped
            for s in core.roll_up(pid, max_depth=1)
        )

    for key, target, args in (
        ("P108", "employs", ("employer", "employee")),
        ("P361", "part", ("part", "whole")),
        ("P527", "part", ("part", "whole")),
    ):
        state = core.get_state_relation(key)
        name = f"{key} -> {target}{args}"
        checks[name] = False
        if state is not None and state.sumo_relation == target:
            source = (state.subject_role, state.object_role)
            checks[name] = (source[::-1] if state.sumo_relation_inverse else source) == args
    return checks


def _reordered(core: LinguisticCoreV2) -> LinguisticCoreV2:
    predicates = []
    for pred in core.predicates:
        links = tuple(
            link.model_copy(update={"role_map": dict(reversed(list(link.role_map.items())))})
            if link.resource == "framenet" and len(link.role_map) > 1 else link
            for link in reversed(pred.external_links)
        )
        predicates.append(pred.model_copy(update={"external_links": links}))
    return LinguisticCoreV2(
        version=core.version, predicates=tuple(predicates),
        hierarchy_edges=tuple(reversed(core.hierarchy_edges)), state_relations=core.state_relations,
    )


def _valid_projection(step: RollUpStepV2, roles: set[str]) -> bool:
    return (
        not step.lossy and not step.ambiguous_roles and not step.dropped_roles
        and step.link_relation in {"exactMatch", "narrowerThan"}
        and step.link_provenance in {"two_model_verified", "three_model_majority", "curated_override"}
        and set(step.relation_path) == {"Inherits from"}
        and len(set(step.mapped_roles.values())) == len(roles) > 0
        and set(step.mapped_roles) == roles
        and step.role_targets == {name: (value,) for name, value in step.mapped_roles.items()}
    )


def evaluate(core: LinguisticCoreV2, *, details: bool = False) -> dict:
    """Count each verified predicate/frame pair once and each returned route separately."""
    verified = Counter(full=0, partial=0, empty=0, no_roles=0)
    exact = verified.copy()
    omissions = []
    reordered = _reordered(core)
    order_failures, strict_failures = [], []
    paths = strict_paths = ambiguous = 0
    for pred in core.predicates:
        pid = pred.predicate_id
        roles = {role.local_name for role in pred.roles}
        for link in pred.verified_framenet_links():
            bound = roles.intersection(link.role_map.values())
            missing = roles - bound
            if not roles:
                kind = "no_roles"
            elif not bound:
                kind = "empty"
            else:
                kind = "partial" if missing else "full"
            verified[kind] += 1
            if link.relation == "exactMatch":
                exact[kind] += 1
                if missing:
                    omissions.append({"predicate": pid, "frame": link.target_id, "missing": sorted(missing)})

        steps = core.roll_up(pid)
        strict = core.roll_up(pid, strict_projection=True)
        paths += len(steps)
        strict_paths += len(strict)
        ambiguous += sum(bool(s.ambiguous_roles) for s in steps)
        if steps != reordered.roll_up(pid) or strict != reordered.roll_up(pid, strict_projection=True):
            order_failures.append(pid)
        if strict != tuple(s for s in steps if not s.retrieval_only) or any(
            not _valid_projection(s, roles) for s in strict
        ):
            strict_failures.append(pid)

    cases = controls(core)
    return {
        "pack": core.version, "predicates": len(core.predicates),
        "controls": len(cases), "failed_controls": [name for name, passed in cases.items() if not passed],
        "verified_links": dict(verified), "exact_links": dict(exact),
        "exact_links_missing_roles": len(omissions),
        "paths": paths, "strict_paths": strict_paths, "ambiguous_paths": ambiguous,
        "order_failures": order_failures, "strict_failures": strict_failures,
        **({"exact_omissions": omissions} if details else {}),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("versions", nargs="*", help="Pack versions to compare using the current reader")
    parser.add_argument("--details", action="store_true", help="List missing roles by exact link")
    args = parser.parse_args()
    reports = []
    for version in args.versions or [None]:
        pack = LinguisticCoreV2.load_default(version) if version else LinguisticCoreV2.load_default()
        reports.append(evaluate(pack, details=args.details))
    print(json.dumps(reports, indent=2))
