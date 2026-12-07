#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Step 3.1: Merge upstream cached rules and custom rules, validate syntax,
deduplicate, and report potential cross-group overlaps.
"""

from __future__ import annotations

import ipaddress
import json
import re
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Set

from source_freshness import custom_rule_sha256, write_text_lf

ROOT = Path(__file__).resolve().parent.parent
CUSTOM_DIR = ROOT / "custom-rules"
UPSTREAM_DIR = ROOT / "upstream-cache"
OUT_DIR = ROOT / "build-cache"

GROUP_FILES: Dict[str, str] = {
    "google_us_strict": "google_us_strict.txt",
    "openai_us_strict": "openai_us_strict.txt",
    "anthropic_us_strict": "anthropic_us_strict.txt",
    "ai_other_us_strict": "ai_other_us_strict.txt",
    "microsoft_proxy": "microsoft_proxy.txt",
    "social_us_strict": "social_us_strict.txt",
    "finance_trading": "finance_trading.txt",
    "bank_us": "bank_us.txt",
    "bank_hk": "bank_hk.txt",
    "bank_uk": "bank_uk.txt",
    "bank_digital": "bank_digital.txt",
    "cn_direct_override": "cn_direct_override.txt",
    "streaming_general": "streaming_general.txt",
    "global_geoip_fine": "global_geoip_fine.txt",
}

DOMAIN_RE = re.compile(r"^(?:\*\.)?[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$")


def clean_raw_token(line: str) -> str:
    """Strip comments, quotes, trailing commas, and surrounding whitespace."""
    line = line.strip()
    if not line or line.startswith("#") or line.startswith("//") or line.startswith(";"):
        return ""
    # Strip inline comment if preceded by whitespace
    line = re.split(r"\s+#", line, maxsplit=1)[0].strip()
    if line.endswith(","):
        line = line[:-1].strip()
    if len(line) >= 2 and ((line[0] == '"' and line[-1] == '"') or (line[0] == "'" and line[-1] == "'")):
        line = line[1:-1].strip()
    return line


def classify_entry(raw: str) -> tuple[str, str] | None:
    """
    Normalize a rule token into (rule_type, value).
    Supported rule_type:
      - geosite
      - geoip
      - domain
      - domain_suffix
      - full_domain
      - ip_cidr
    """
    if not raw:
        return None

    # Check IP / CIDR first
    try:
        net = ipaddress.ip_network(raw, strict=False)
        return ("ip_cidr", str(net))
    except ValueError:
        pass

    lower = raw.lower()
    if lower.startswith("geosite:"):
        val = raw.split(":", 1)[1].strip()
        return ("geosite", val) if val else None

    if lower.startswith("geoip:"):
        val = raw.split(":", 1)[1].strip().lower()
        return ("geoip", val) if val else None

    if lower.startswith("full:"):
        val = raw.split(":", 1)[1].strip().lower()
        return ("full_domain", val) if val else None

    if lower.startswith("domain-suffix:") or lower.startswith("domain_suffix:"):
        val = raw.split(":", 1)[1].strip().lower().lstrip(".")
        return ("domain_suffix", val) if val else None

    if lower.startswith("domain:"):
        val = raw.split(":", 1)[1].strip().lower()
        # Keep compatibility with user's domain: entries while stripping leading dot if any
        val = val.lstrip(".")
        if DOMAIN_RE.match(val):
            return ("domain_suffix", val)
        return None

    # Plain domain or wildcard domain
    if raw.startswith("*."):
        val = raw[2:].strip().lower()
        if DOMAIN_RE.match(val):
            return ("domain_suffix", val)
        return None

    if DOMAIN_RE.match(lower):
        return ("domain_suffix", lower)

    return None


def parse_clash_yaml_payload(path: Path) -> List[str]:
    """Extract payload lines from a Clash classical rule provider YAML if present."""
    if not path.exists():
        return []
    items: List[str] = []
    in_payload = False
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        stripped = line.strip()
        if stripped == "payload:":
            in_payload = True
            continue
        if in_payload:
            if not stripped or stripped.startswith("#"):
                continue
            if not line.startswith((" ", "\t", "-")):
                break
            if stripped.startswith("-"):
                token = stripped[1:].strip().strip("'\"")
                parts = [p.strip() for p in token.split(",")]
                if len(parts) >= 2:
                    rtype = parts[0].upper()
                    val = parts[1]
                    if rtype == "DOMAIN":
                        items.append(f"full:{val}")
                    elif rtype in ("DOMAIN-SUFFIX", "HOST-SUFFIX"):
                        items.append(f"domain:{val}")
                    elif rtype in ("IP-CIDR", "IP-CIDR6"):
                        items.append(val)
                    elif rtype == "GEOSITE":
                        items.append(f"geosite:{val}")
                    elif rtype == "GEOIP":
                        items.append(f"geoip:{val}")
                else:
                    items.append(token)
    return items


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    merged: Dict[str, Dict[str, List[str]]] = {}
    invalid_entries: List[str] = []
    entry_groups: Dict[tuple[str, str], List[str]] = defaultdict(list)

    for group_name, filename in GROUP_FILES.items():
        filepath = CUSTOM_DIR / filename
        buckets: Dict[str, Set[str]] = defaultdict(set)

        if filepath.exists():
            for line_no, raw_line in enumerate(filepath.read_text(encoding="utf-8").splitlines(), start=1):
                cleaned = clean_raw_token(raw_line)
                if not cleaned:
                    continue
                parsed = classify_entry(cleaned)
                if parsed is None:
                    invalid_entries.append(f"{filename}:{line_no} -> {cleaned}")
                    continue
                rtype, val = parsed
                buckets[rtype].add(val)
                entry_groups[(rtype, val)].append(group_name)

        merged[group_name] = {
            k: sorted(v) for k, v in sorted(buckets.items())
        }

    # Also collect upstream CN direct / CDN & adblock lists as reference metadata
    upstream_stats: Dict[str, int] = {}
    upstream_candidates = {
        "dustinwin_cdn": UPSTREAM_DIR / "dustinwin" / "cdnlist.txt",
        "dustinwin_cn": UPSTREAM_DIR / "dustinwin" / "cn.txt",
        "loyalsoldier_cncidr": UPSTREAM_DIR / "cn-cdn" / "cncidr.txt",
        "loyalsoldier_direct": UPSTREAM_DIR / "cn-cdn" / "loyalsoldier-direct-list.txt",
        "blackmatrix7_chinamax": UPSTREAM_DIR / "blackmatrix7" / "ChinaMax.yaml",
        "blackmatrix7_ads": UPSTREAM_DIR / "blackmatrix7" / "Advertising.yaml",
        "blackmatrix7_adslite": UPSTREAM_DIR / "blackmatrix7" / "AdvertisingLite.yaml",
        "blackmatrix7_privacy": UPSTREAM_DIR / "blackmatrix7" / "Privacy.yaml",
        "blackmatrix7_hijacking": UPSTREAM_DIR / "blackmatrix7" / "Hijacking.yaml",
        "anti_ad": UPSTREAM_DIR / "adblock" / "anti-ad-clash.yaml",
    }

    for key, p in upstream_candidates.items():
        if not p.exists():
            upstream_stats[key] = 0
            continue
        if p.suffix.lower() == ".yaml":
            upstream_stats[key] = len(parse_clash_yaml_payload(p))
        else:
            lines = [clean_raw_token(x) for x in p.read_text(encoding="utf-8", errors="ignore").splitlines()]
            upstream_stats[key] = len([x for x in lines if x])

    overlaps = {
        f"{rtype}:{val}": groups
        for (rtype, val), groups in sorted(entry_groups.items())
        if len(groups) > 1
    }

    payload = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
        "source_sha256": {"custom_rules": custom_rule_sha256(ROOT)},
        "groups": merged,
        "upstream_counts": upstream_stats,
        "invalid_entries": invalid_entries,
        "overlaps": overlaps,
    }

    write_text_lf(
        OUT_DIR / "merged_rules.json",
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
    )

    report_lines = [
        "# Merge & Validation Report",
        "",
        f"- Generated at (UTC): {payload['generated_at_utc']}",
        f"- Total custom groups: {len(merged)}",
        f"- Custom rule sources fingerprinted: {len(payload['source_sha256']['custom_rules'])}",
        f"- Invalid entries skipped: {len(invalid_entries)}",
        f"- Cross-group overlapping rules: {len(overlaps)}",
        "",
        "## Group Rule Counts",
        "",
    ]

    for gname, gdata in merged.items():
        total_g = sum(len(v) for v in gdata.values())
        detail = ", ".join(f"{k}={len(v)}" for k, v in gdata.items())
        report_lines.append(f"- `{gname}`: **{total_g}** ({detail})")

    report_lines.extend(["", "## Upstream Source Counts", ""])
    for skey, scnt in upstream_stats.items():
        report_lines.append(f"- `{skey}`: {scnt}")

    if invalid_entries:
        report_lines.extend(["", "## Invalid Entries", ""])
        for item in invalid_entries:
            report_lines.append(f"- `{item}`")

    if overlaps:
        report_lines.extend(["", "## Cross-Group Overlaps (Review Priority Order)", ""])
        for rule_key, grps in overlaps.items():
            report_lines.append(f"- `{rule_key}` -> {', '.join(grps)}")

    write_text_lf(OUT_DIR / "MERGE_REPORT.md", "\n".join(report_lines) + "\n")
    print(f"Merged {len(merged)} groups; overlaps={len(overlaps)}; invalid={len(invalid_entries)}")


if __name__ == "__main__":
    main()
