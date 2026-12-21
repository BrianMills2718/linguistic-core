# Milestone B — End-to-End Multi-Event Extraction Verification

- **Pack:** `linguistic_core@0.5.0` (`9,435` predicates, `138` state relations, `33` cross-linked states)
- **Stage 1 Decomposer:** `anthropic/claude-haiku-5.5` (surface spans + nesting only; zero ontology IDs)
- **Stage 2 Router + Stage 3 Role Binder:** OpenRouter Jev (`~typesafe/jev-latest`) over unmodified SUMO `Merge.kif`
- **Totals across `6` passages:** `16` extracted assertions, `4` nested `relation_assertion` links, `$0.00867` total cost, `20.03s` wall time.

## Multi-sentence idiom (firing context)
> Q3 earnings missed badly and leadership ordered 15% layoffs. On Friday, Acme gave Jane the ax.

| ID | Target Span | Canonical ID | Scope | Role Bindings | Cross-Linked States | Unmapped |
| --- | --- | --- | --- | --- | --- | --- |
| `e1` | `missed badly` | `lc:shortfall.01` | `affirmed / actual / completed` | `entity_falling_short` -> `Q3 earnings` | — | `badly` (unmapped_modifier) |
| `e2` | `ordered` | `lc:order.01` | `affirmed / actual / completed` | `forcer` -> `leadership`; `impelled_action` -> **event `e3`** | — | — |
| `e3` | `layoffs` | `lc:furlough.01` | `affirmed / actual / prospective` | — | — | `15%` (unmapped_modifier) |
| `e4` | `gave Jane the ax` | `lc:fire.02` | `affirmed / actual / completed` | `employer` -> `Acme`; `ex_employee` -> `Jane` | — | `On Friday` (unmapped_modifier) |

*Cost:* `$0.00435` (`Stage 1: $0.00045`, `Jev Stages 2+3: $0.00390`) · *Latency:* `5.09s` · *Structural projection:* `3` `RelationAssertionV1` objects (`omitted=1`, `degraded_refs=1`).

## Multi-sentence idiom (literal woodcutting context)
> The cabin was running low on firewood before the storm. On Friday, Acme gave Jane the ax and a rope.

| ID | Target Span | Canonical ID | Scope | Role Bindings | Cross-Linked States | Unmapped |
| --- | --- | --- | --- | --- | --- | --- |
| `e1` | `running low` | `lc:spend.04` | `affirmed / actual / ongoing` | `thing_used_up` -> `firewood` | — | `The cabin` (unmapped_modifier); `before the storm` (unmapped_modifier) |
| `e2` | `storm` | `lc:storm.01` | `affirmed / actual / prospective` | — | — | — |
| `e3` | `gave` | `lc:give.01` | `affirmed / actual / completed` | `giver` -> `Acme`; `entity_given_to` -> `Jane`; `thing_given` -> `the ax and a rope` | — | `On Friday` (unmapped_modifier) |

*Cost:* `$0.00107` (`Stage 1: $0.00047`, `Jev Stages 2+3: $0.00060`) · *Latency:* `4.67s` · *Structural projection:* `2` `RelationAssertionV1` objects (`omitted=1`, `degraded_refs=0`).

## Nested cancellation (reified merger)
> Under antitrust pressure, Acme called off the merger with Beta.

| ID | Target Span | Canonical ID | Scope | Role Bindings | Cross-Linked States | Unmapped |
| --- | --- | --- | --- | --- | --- | --- |
| `e1` | `called off` | `lc:abort.01` | `affirmed / actual / completed` | `causer_agent` -> `Acme`; `entity_aborted` -> **event `e2`** | — | `Under antitrust pressure` (unmapped_modifier) |
| `e2` | `the merger` | `lc:merge.01` | `negated / planned / prospective` | `agent_mixer` -> `Acme`; `ingredient_two` -> `Beta` | — | — |

*Cost:* `$0.00096` (`Stage 1: $0.00020`, `Jev Stages 2+3: $0.00077`) · *Latency:* `2.45s` · *Structural projection:* `2` `RelationAssertionV1` objects (`omitted=0`, `degraded_refs=0`).

## Nested announcement (reified acquisition)
> In a press release today, Acme announced the acquisition of Beta.

| ID | Target Span | Canonical ID | Scope | Role Bindings | Cross-Linked States | Unmapped |
| --- | --- | --- | --- | --- | --- | --- |
| `e1` | `acquisition` | `lc:acquire.01` | `affirmed / actual / completed` | `agent_entity_acquiring_something` -> `Acme`; `thing_acquired` -> `Beta` | — | — |
| `e2` | `announced` | `lc:announce.01` | `affirmed / actual / completed` | `announcer` -> `Acme`; `utterance` -> **event `e1`** | — | `today` (unmapped_modifier); `In a press release` (unmapped_modifier) |

*Cost:* `$0.00076` (`Stage 1: $0.00021`, `Jev Stages 2+3: $0.00055`) · *Latency:* `2.89s` · *Structural projection:* `2` `RelationAssertionV1` objects (`omitted=0`, `degraded_refs=0`).

## Nested denial (reified acquisition)
> Acme denied that it acquired Beta.

| ID | Target Span | Canonical ID | Scope | Role Bindings | Cross-Linked States | Unmapped |
| --- | --- | --- | --- | --- | --- | --- |
| `e1` | `acquired` | `lc:acquire.01` | `negated / actual / completed` | `agent_entity_acquiring_something` -> `it`; `thing_acquired` -> `Beta` | — | — |
| `e2` | `denied` | `lc:naysay.01` | `affirmed / actual / completed` | `speaker_naysayer` -> `Acme`; `entity_position_opposed` -> **event `e1`** | — | — |

*Cost:* `$0.00063` (`Stage 1: $0.00018`, `Jev Stages 2+3: $0.00044`) · *Latency:* `2.55s` · *Structural projection:* `2` `RelationAssertionV1` objects (`omitted=0`, `degraded_refs=0`).

## Multiple persistent states + verb-expressed state cross-link
> Alice works for Acme, which is headquartered in Austin, and she wears a blue wool coat.

| ID | Target Span | Canonical ID | Scope | Role Bindings | Cross-Linked States | Unmapped |
| --- | --- | --- | --- | --- | --- | --- |
| `e1` | `works for` | `lc.state:employer` | `affirmed / actual / ongoing` | `employee` -> `Alice`; `employer` -> `Acme` | — | — |
| `e2` | `headquartered in` | `lc.state:headquarters_location` | `affirmed / actual / ongoing` | `organization` -> `Acme`; `location` -> `Austin` | — | — |
| `e3` | `wears` | `lc:wear.01` | `affirmed / actual / ongoing` | `wearer` -> `she`; `clothing` -> `a blue wool coat` | `lc.state:wears` | — |

*Cost:* `$0.00090` (`Stage 1: $0.00023`, `Jev Stages 2+3: $0.00067`) · *Latency:* `2.37s` · *Structural projection:* `3` `RelationAssertionV1` objects (`omitted=0`, `degraded_refs=0`).

