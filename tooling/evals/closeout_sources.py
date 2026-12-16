"""Read Closeout procedures only from the selected fixture tree."""

from pathlib import Path


def procedure(entry: Path, text: str, name: str) -> str:
    if f"(references/{name})" not in text:
        return text  # Older revisions inline this step.
    source = entry.parent / "references" / name
    try:
        return source.read_text(encoding="utf-8")
    except OSError as exc:
        raise SystemExit(f"FAILED: {entry} requires {source} ({exc.strerror}). "
                         "Extract the entire Closeout directory from the same revision.") from exc
