"""Fingerprint custom rule inputs and reject stale merged caches."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any, Dict


def custom_rule_sha256(root: Path) -> Dict[str, str]:
    """Return stable SHA-256 hashes for every custom .txt rule source."""
    custom_dir = root / "custom-rules"
    return {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(custom_dir.glob("*.txt"))
    }


def ensure_custom_rules_current(merged_doc: Dict[str, Any], root: Path) -> None:
    """Fail closed when merged_rules.json predates any custom rule source."""
    expected = merged_doc.get("source_sha256", {}).get("custom_rules")
    actual = custom_rule_sha256(root)
    if expected != actual:
        previous = expected if isinstance(expected, dict) else {}
        changed = sorted(
            name for name in set(previous) | set(actual)
            if previous.get(name) != actual.get(name)
        )
        raise ValueError(
            "Merged rule cache is stale or missing custom-rule fingerprints "
            f"({', '.join(changed) or 'unknown source'}); "
            "run py -3 scripts/fetch_and_merge.py before building."
        )


def write_text_lf(path: Path, content: str) -> None:
    """Write UTF-8 text with stable LF endings on every operating system."""
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        stream.write(content)
