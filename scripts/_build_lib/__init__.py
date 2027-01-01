"""Build-time helper library for offline linguistic-core pack compilation scripts (excluded from runtime wheel per ADR-0049)."""

from pathlib import Path


def require_staging_directory(directory: Path) -> None:
    """Prevent construction commands from mutating bundled release directories."""
    packs = Path(__file__).resolve().parents[2] / "ontology_packs" / "linguistic_core"
    resolved = directory.resolve()
    if resolved.is_relative_to(packs):
        path = resolved.relative_to(packs)
        if not path.parts or path.parts[0][0].isdigit():
            raise ValueError("Refusing to edit a released pack. Supply a staging directory.")
