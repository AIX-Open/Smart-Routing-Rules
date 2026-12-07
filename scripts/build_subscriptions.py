#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Step 3.5: Aggregate built artifacts into dist/subscriptions/, generate Base64
subscription payloads, and write dist/BUILD_MANIFEST.md.
"""

from __future__ import annotations

import base64
import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

from source_freshness import ensure_custom_rules_current, write_text_lf

ROOT = Path(__file__).resolve().parent.parent
DIST_ROOT = ROOT / "dist"
SUB_DIR = DIST_ROOT / "subscriptions"
MERGED_FILE = ROOT / "build-cache" / "merged_rules.json"


def sha256_file(path: Path) -> str:
    """Compute hex SHA-256 checksum of a file."""
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def copy_if_exists(src: Path, dst: Path) -> bool:
    """Copy src to dst if src exists."""
    if not src.exists():
        return False
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    return True


def main() -> None:
    SUB_DIR.mkdir(parents=True, exist_ok=True)

    artifact_map: Dict[str, Path] = {
        "mihomo-smart-routing.yaml": DIST_ROOT / "mihomo" / "mihomo-smart-routing.yaml",
        "singbox-smart-routing.json": DIST_ROOT / "singbox" / "singbox-smart-routing.json",
        "v2rayn-smart-routing.json": DIST_ROOT / "v2rayn" / "v2rayn-smart-routing.json",
        "v2rayn-dns.json": DIST_ROOT / "v2rayn" / "v2rayn-dns.json",
    }

    copied: List[str] = []
    for out_name, src_path in artifact_map.items():
        if copy_if_exists(src_path, SUB_DIR / out_name):
            copied.append(out_name)

    # Also copy individual rule files into dist/subscriptions/rules/
    for client_dir in ("mihomo", "singbox"):
        rules_src = DIST_ROOT / client_dir / "rules"
        rules_dst = SUB_DIR / "rules" / client_dir
        if rules_src.exists():
            rules_dst.mkdir(parents=True, exist_ok=True)
            for item in rules_src.iterdir():
                if item.is_file():
                    shutil.copy2(item, rules_dst / item.name)

    # Build Base64 subscription links index (for clients supporting Base64 profile index)
    raw_index_lines = [f"# Smart Routing Subscription Index ({datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')} UTC)"]
    for name in copied:
        raw_index_lines.append(name)
    b64_index = base64.b64encode("\n".join(raw_index_lines).encode("utf-8")).decode("ascii")
    write_text_lf(SUB_DIR / "index-base64.txt", b64_index + "\n")

    # Collect summary stats from merged_rules.json if present
    if not MERGED_FILE.exists():
        raise FileNotFoundError(f"Missing {MERGED_FILE}; run scripts/fetch_and_merge.py first.")
    merged_doc = json.loads(MERGED_FILE.read_text(encoding="utf-8"))
    ensure_custom_rules_current(merged_doc, ROOT)
    group_counts: Dict[str, int] = {}
    for gname, gdata in merged_doc.get("groups", {}).items():
        group_counts[gname] = sum(len(v) for v in gdata.values())

    manifest_lines = [
        "# Build & Subscription Manifest",
        "",
        f"- Built at (UTC): {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')}",
        f"- Subscription files ready: {len(copied)}",
        "",
        "## Subscription Endpoints (`dist/subscriptions/`)",
        "",
    ]

    for name in sorted(copied + ["index-base64.txt"]):
        f_path = SUB_DIR / name
        if f_path.exists():
            digest = sha256_file(f_path)
            size = f_path.stat().st_size
            manifest_lines.append(f"- `{name}` — `{size}` bytes | sha256: `{digest[:16]}...`")

    if group_counts:
        manifest_lines.extend(["", "## Custom Rule Group Totals", ""])
        for gname, cnt in group_counts.items():
            manifest_lines.append(f"- `{gname}`: {cnt} normalized entries")

    write_text_lf(DIST_ROOT / "BUILD_MANIFEST.md", "\n".join(manifest_lines) + "\n")
    print(f"Aggregated {len(copied)} subscription profiles into {SUB_DIR}.")


if __name__ == "__main__":
    main()
