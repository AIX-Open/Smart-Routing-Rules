#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Step 3.2: Build Mihomo (Clash Meta) rule providers and full subscription profile
from build-cache/merged_rules.json and templates/mihomo-template.yaml.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List

from source_freshness import ensure_custom_rules_current, write_text_lf

ROOT = Path(__file__).resolve().parent.parent
MERGED_FILE = ROOT / "build-cache" / "merged_rules.json"
TEMPLATE_FILE = ROOT / "templates" / "mihomo-template.yaml"
DIST_DIR = ROOT / "dist" / "mihomo"
RULES_OUT_DIR = DIST_DIR / "rules"


def group_to_classical_payload(group_data: Dict[str, List[str]]) -> List[str]:
    """Convert normalized group buckets into Clash classical payload lines."""
    lines: List[str] = []

    for dom in group_data.get("full_domain", []):
        lines.append(f"DOMAIN,{dom}")

    for dom in group_data.get("domain_suffix", []):
        lines.append(f"DOMAIN-SUFFIX,{dom}")

    for cidr in group_data.get("ip_cidr", []):
        prefix = "IP-CIDR6" if ":" in cidr else "IP-CIDR"
        lines.append(f"{prefix},{cidr},no-resolve")

    return lines


def group_to_inline_rules(group_name: str, group_data: Dict[str, List[str]], target_group: str) -> List[str]:
    """Convert group entries into Mihomo inline rules targeting target_group."""
    rules: List[str] = []
    no_resolve_suffix = ",no-resolve" if target_group != "🛑 广告与严格阻断" else ""

    for gs in group_data.get("geosite", []):
        rules.append(f"GEOSITE,{gs},{target_group}")

    for dom in group_data.get("full_domain", []):
        rules.append(f"DOMAIN,{dom},{target_group}")

    for dom in group_data.get("domain_suffix", []):
        rules.append(f"DOMAIN-SUFFIX,{dom},{target_group}")

    for cidr in group_data.get("ip_cidr", []):
        prefix = "IP-CIDR6" if ":" in cidr else "IP-CIDR"
        rules.append(f"{prefix},{cidr},{target_group}{no_resolve_suffix}")

    for gi in group_data.get("geoip", []):
        rules.append(f"GEOIP,{gi},{target_group}{no_resolve_suffix}")

    return rules


def write_classical_yaml(path: Path, payload: List[str]) -> None:
    """Write a Clash classical rule-provider YAML file."""
    out_lines = ["payload:"]
    for item in payload:
        out_lines.append(f"  - '{item}'")
    write_text_lf(path, "\n".join(out_lines) + "\n")


def main() -> None:
    if not MERGED_FILE.exists():
        raise FileNotFoundError(f"Missing {MERGED_FILE}; run scripts/fetch_and_merge.py first.")
    if not TEMPLATE_FILE.exists():
        raise FileNotFoundError(f"Missing {TEMPLATE_FILE}.")

    RULES_OUT_DIR.mkdir(parents=True, exist_ok=True)
    merged_doc = json.loads(MERGED_FILE.read_text(encoding="utf-8"))
    ensure_custom_rules_current(merged_doc, ROOT)
    groups: Dict[str, Dict[str, List[str]]] = merged_doc.get("groups", {})

    # 1. Export individual classical rule provider files for every group
    for gname, gdata in groups.items():
        payload = group_to_classical_payload(gdata)
        write_classical_yaml(RULES_OUT_DIR / f"{gname}.yaml", payload)

    # 2. Build ordered inline rules respecting golden priority order
    ordered_rules: List[str] = [
        # Layer 1/2: LAN & Private
        "GEOSITE,private,🇨🇳 国内直连",
        "GEOIP,private,🇨🇳 国内直连,no-resolve",
        # Layer 3: Ads / Privacy / Hijacking (custom overrides + upstream)
    ]

    us_strict_groups = [
        "google_us_strict",
        "openai_us_strict",
        "anthropic_us_strict",
        "ai_other_us_strict",
        "social_us_strict",
    ]
    for g in us_strict_groups:
        ordered_rules.extend(group_to_inline_rules(g, groups.get(g, {}), "🇺🇸 美国强制出口"))

    ordered_rules.extend(group_to_inline_rules("microsoft_proxy", groups.get("microsoft_proxy", {}), "🚀 延迟最低代理"))

    # Layer 5: Finance & Country Banks
    for g in ["finance_trading", "bank_digital"]:
        ordered_rules.extend(group_to_inline_rules(g, groups.get(g, {}), "🏦 金融与银行分流"))

    ordered_rules.extend(group_to_inline_rules("bank_us", groups.get("bank_us", {}), "🇺🇸 美国强制出口"))
    ordered_rules.extend(group_to_inline_rules("bank_hk", groups.get("bank_hk", {}), "🇭🇰 香港节点组"))
    ordered_rules.extend(group_to_inline_rules("bank_uk", groups.get("bank_uk", {}), "🇬🇧 英国银行组(GB/SG/HK)"))

    # Layer 6: CN Direct & CDN Override (including Binance & CN media)
    ordered_rules.extend(group_to_inline_rules("cn_direct_override", groups.get("cn_direct_override", {}), "🇨🇳 国内直连"))

    # Layer 7: Streaming / Dev / General / GeoIP fine
    ordered_rules.extend(group_to_inline_rules("streaming_general", groups.get("streaming_general", {}), "🚀 延迟最低代理"))
    ordered_rules.extend(group_to_inline_rules("global_geoip_fine", groups.get("global_geoip_fine", {}), "🚀 延迟最低代理"))

    # Layer 8: Fallback
    ordered_rules.append("MATCH,🚀 延迟最低代理")

    # Deduplicate rules while preserving first-seen order
    seen_rules = set()
    final_rules: List[str] = []
    for r in ordered_rules:
        if r not in seen_rules:
            seen_rules.add(r)
            final_rules.append(r)

    template_text = TEMPLATE_FILE.read_text(encoding="utf-8")
    marker = "rules:\n"
    if marker in template_text:
        head = template_text.split(marker, 1)[0]
    else:
        head = template_text.rstrip() + "\n"

    rules_block = "rules:\n" + "".join(f'  - "{r}"\n' for r in final_rules)
    write_text_lf(DIST_DIR / "mihomo-smart-routing.yaml", head + rules_block)
    print(f"Built Mihomo rule providers ({len(groups)}) and full profile with {len(final_rules)} rules.")


if __name__ == "__main__":
    main()
