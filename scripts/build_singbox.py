#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Step 3.3: Build Sing-box rule-set JSON files and subscription profile
from build-cache/merged_rules.json and templates/singbox-template.json.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
MERGED_FILE = ROOT / "build-cache" / "merged_rules.json"
TEMPLATE_FILE = ROOT / "templates" / "singbox-template.json"
DIST_DIR = ROOT / "dist" / "singbox"
RULES_OUT_DIR = DIST_DIR / "rules"


def build_singbox_headless_ruleset(group_data: Dict[str, List[str]]) -> Dict[str, Any]:
    """Build a Sing-box rule-set (version 2/3 compatible headless JSON) from group buckets."""
    rule_obj: Dict[str, Any] = {}

    domains: List[str] = []
    domain_suffixes: List[str] = []
    ip_cidrs: List[str] = []

    for dom in group_data.get("full_domain", []):
        if dom not in domains:
            domains.append(dom)

    for dom in group_data.get("domain_suffix", []):
        if dom not in domain_suffixes:
            domain_suffixes.append(dom)

    for cidr in group_data.get("ip_cidr", []):
        if cidr not in ip_cidrs:
            ip_cidrs.append(cidr)

    if domains:
        rule_obj["domain"] = domains
    if domain_suffixes:
        rule_obj["domain_suffix"] = domain_suffixes
    if ip_cidrs:
        rule_obj["ip_cidr"] = ip_cidrs

    return {
        "version": 2,
        "rules": [rule_obj] if rule_obj else [],
    }


def group_to_route_rules(group_data: Dict[str, List[str]], outbound_tag: str) -> List[Dict[str, Any]]:
    """Convert non-geosite/geoip buckets into Sing-box route rules."""
    rules: List[Dict[str, Any]] = []

    domains = group_data.get("full_domain", [])
    domain_suffixes = group_data.get("domain_suffix", [])
    ip_cidrs = group_data.get("ip_cidr", [])

    if domains or domain_suffixes:
        d_rule: Dict[str, Any] = {"outbound": outbound_tag}
        if domains:
            d_rule["domain"] = domains
        if domain_suffixes:
            d_rule["domain_suffix"] = domain_suffixes
        rules.append(d_rule)

    if ip_cidrs:
        rules.append({
            "ip_cidr": ip_cidrs,
            "outbound": outbound_tag,
        })

    return rules


def main() -> None:
    if not MERGED_FILE.exists():
        raise FileNotFoundError(f"Missing {MERGED_FILE}; run scripts/fetch_and_merge.py first.")
    if not TEMPLATE_FILE.exists():
        raise FileNotFoundError(f"Missing {TEMPLATE_FILE}.")

    RULES_OUT_DIR.mkdir(parents=True, exist_ok=True)
    merged_doc = json.loads(MERGED_FILE.read_text(encoding="utf-8"))
    groups: Dict[str, Dict[str, List[str]]] = merged_doc.get("groups", {})

    # 1. Export headless rule-set JSON files for every group
    for gname, gdata in groups.items():
        ruleset_doc = build_singbox_headless_ruleset(gdata)
        (RULES_OUT_DIR / f"{gname}.json").write_text(
            json.dumps(ruleset_doc, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    # 2. Load template and inject custom routing rules in golden priority order
    config: Dict[str, Any] = json.loads(TEMPLATE_FILE.read_text(encoding="utf-8"))
    route_section = config.setdefault("route", {})
    existing_rules: List[Dict[str, Any]] = route_section.get("rules", [])

    custom_route_rules: List[Dict[str, Any]] = []

    us_strict_groups = [
        "google_us_strict",
        "openai_us_strict",
        "anthropic_us_strict",
        "ai_other_us_strict",
        "social_us_strict",
    ]
    for g in us_strict_groups:
        custom_route_rules.extend(group_to_route_rules(groups.get(g, {}), "🇺🇸 美国强制出口"))

    for g in ["finance_trading", "bank_digital"]:
        custom_route_rules.extend(group_to_route_rules(groups.get(g, {}), "🏦 金融与银行分流"))

    custom_route_rules.extend(group_to_route_rules(groups.get("bank_us", {}), "🇺🇸 美国强制出口"))
    custom_route_rules.extend(group_to_route_rules(groups.get("bank_hk", {}), "🇭🇰 香港节点组"))
    custom_route_rules.extend(group_to_route_rules(groups.get("bank_uk", {}), "🇬🇧 英国银行组(GB/SG/HK)"))
    custom_route_rules.extend(group_to_route_rules(groups.get("cn_direct_override", {}), "🇨🇳 国内直连"))
    custom_route_rules.extend(group_to_route_rules(groups.get("streaming_general", {}), "🚀 延迟最低代理"))
    custom_route_rules.extend(group_to_route_rules(groups.get("global_geoip_fine", {}), "🚀 延迟最低代理"))

    # Insert custom rules right after hijack-dns & udp/443 block rules
    insert_idx = 0
    for idx, r in enumerate(existing_rules):
        if r.get("action") == "hijack-dns" or r.get("port") == 443:
            insert_idx = idx + 1

    merged_route_rules = (
        existing_rules[:insert_idx]
        + custom_route_rules
        + existing_rules[insert_idx:]
    )
    route_section["rules"] = merged_route_rules
    route_section["final"] = "🚀 延迟最低代理"

    (DIST_DIR / "singbox-smart-routing.json").write_text(
        json.dumps(config, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Built Sing-box rulesets ({len(groups)}) and profile with {len(merged_route_rules)} route rules.")


if __name__ == "__main__":
    main()
