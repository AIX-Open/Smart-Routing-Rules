#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Step 3.4: Build v2rayN (Xray-core) routing rules and DNS configuration
from build-cache/merged_rules.json and templates/v2rayn-dns-template.json.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
MERGED_FILE = ROOT / "build-cache" / "merged_rules.json"
TEMPLATE_FILE = ROOT / "templates" / "v2rayn-dns-template.json"
DIST_DIR = ROOT / "dist" / "v2rayn"


def format_xray_domains(group_data: Dict[str, List[str]]) -> List[str]:
    """Convert normalized group domain buckets into Xray routing domain syntax."""
    domains: List[str] = []

    for gs in group_data.get("geosite", []):
        entry = f"geosite:{gs}"
        if entry not in domains:
            domains.append(entry)

    for dom in group_data.get("full_domain", []):
        entry = f"full:{dom}"
        if entry not in domains:
            domains.append(entry)

    for dom in group_data.get("domain_suffix", []):
        entry = f"domain:{dom}"
        if entry not in domains:
            domains.append(entry)

    return domains


def format_xray_ips(group_data: Dict[str, List[str]]) -> List[str]:
    """Convert normalized group IP/GeoIP buckets into Xray routing IP syntax."""
    ips: List[str] = []

    for cidr in group_data.get("ip_cidr", []):
        if cidr not in ips:
            ips.append(cidr)

    for gi in group_data.get("geoip", []):
        entry = f"geoip:{gi}"
        if entry not in ips:
            ips.append(entry)

    return ips


def append_group_rules(
    rules: List[Dict[str, Any]],
    group_data: Dict[str, List[str]],
    outbound_tag: str,
) -> None:
    """Append domain and IP routing rules for a group to Xray rules list."""
    domains = format_xray_domains(group_data)
    ips = format_xray_ips(group_data)

    if domains:
        rules.append({
            "type": "field",
            "domain": domains,
            "outboundTag": outbound_tag,
        })

    if ips:
        rules.append({
            "type": "field",
            "ip": ips,
            "outboundTag": outbound_tag,
        })


def main() -> None:
    if not MERGED_FILE.exists():
        raise FileNotFoundError(f"Missing {MERGED_FILE}; run scripts/fetch_and_merge.py first.")
    if not TEMPLATE_FILE.exists():
        raise FileNotFoundError(f"Missing {TEMPLATE_FILE}.")

    DIST_DIR.mkdir(parents=True, exist_ok=True)
    merged_doc = json.loads(MERGED_FILE.read_text(encoding="utf-8"))
    groups: Dict[str, Dict[str, List[str]]] = merged_doc.get("groups", {})
    template_doc: Dict[str, Any] = json.loads(TEMPLATE_FILE.read_text(encoding="utf-8"))

    # Export standalone anti-leak DNS & hijack config for v2rayN
    (DIST_DIR / "v2rayn-dns.json").write_text(
        json.dumps(template_doc, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    routing_rules: List[Dict[str, Any]] = []

    # Keep 53-port DNS hijack rule at the top if present in template
    for r in template_doc.get("routing", {}).get("rules", []):
        if r.get("outboundTag") == "dns-out":
            routing_rules.append(r)

    # Layer 4: Strict US exit for Google / OpenAI / Anthropic / Other AI / Social
    us_strict_groups = [
        "google_us_strict",
        "openai_us_strict",
        "anthropic_us_strict",
        "ai_other_us_strict",
        "social_us_strict",
    ]
    for g in us_strict_groups:
        append_group_rules(routing_rules, groups.get(g, {}), "US-Strict")

    # Layer 5: Finance & Country Banks
    for g in ["finance_trading", "bank_digital"]:
        append_group_rules(routing_rules, groups.get(g, {}), "Finance-Proxy")

    append_group_rules(routing_rules, groups.get("bank_us", {}), "US-Strict")
    append_group_rules(routing_rules, groups.get("bank_hk", {}), "HK-Bank")
    append_group_rules(routing_rules, groups.get("bank_uk", {}), "UK-Bank-SG-HK")

    # Layer 6: CN Direct Override (including Binance & CN media)
    append_group_rules(routing_rules, groups.get("cn_direct_override", {}), "direct")

    # Layer 7: Streaming / Dev / General / GeoIP fine -> Low-latency / Proxy
    append_group_rules(routing_rules, groups.get("streaming_general", {}), "proxy")
    append_group_rules(routing_rules, groups.get("global_geoip_fine", {}), "proxy")

    routing_doc = {
        "domainStrategy": "IPIfNonMatch",
        "rules": routing_rules,
    }

    (DIST_DIR / "v2rayn-smart-routing.json").write_text(
        json.dumps(routing_doc, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Built v2rayN DNS config and {len(routing_rules)} Xray routing rules.")


if __name__ == "__main__":
    main()
