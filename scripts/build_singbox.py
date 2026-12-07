#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Step 3.3: Build Sing-box rule-set JSON files and subscription profile
from build-cache/merged_rules.json and templates/singbox-template.json.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List

from source_freshness import ensure_custom_rules_current, write_text_lf

ROOT = Path(__file__).resolve().parent.parent
MERGED_FILE = ROOT / "build-cache" / "merged_rules.json"
TEMPLATE_FILE = ROOT / "templates" / "singbox-template.json"
DIST_DIR = ROOT / "dist" / "singbox"
RULES_OUT_DIR = DIST_DIR / "rules"


def load_json_strict(path: Path, label: str) -> Dict[str, Any]:
    """Load and validate a JSON object file with clear error context."""
    if not path.exists():
        raise FileNotFoundError(f"[{label}] File not found: {path}")
    raw = path.read_text(encoding="utf-8")
    if not raw.strip():
        raise ValueError(f"[{label}] File is empty: {path}")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"[{label}] Invalid JSON in {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"[{label}] Expected JSON object at root of {path}, got {type(data).__name__}")
    return data


def build_singbox_headless_ruleset(group_data: Dict[str, Any]) -> Dict[str, Any]:
    """Build a Sing-box rule-set headless JSON from group buckets."""
    domains: List[str] = []
    domain_suffixes: List[str] = []
    ip_cidrs: List[str] = []

    for dom in group_data.get("full_domain") or []:
        if isinstance(dom, str) and dom and dom not in domains:
            domains.append(dom)

    for dom in group_data.get("domain_suffix") or []:
        if isinstance(dom, str) and dom and dom not in domain_suffixes:
            domain_suffixes.append(dom)

    for cidr in group_data.get("ip_cidr") or []:
        if isinstance(cidr, str) and cidr and cidr not in ip_cidrs:
            ip_cidrs.append(cidr)

    rule_obj: Dict[str, Any] = {}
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


def group_to_route_rules(group_data: Dict[str, Any], outbound_tag: str) -> List[Dict[str, Any]]:
    """Convert non-geosite/geoip buckets into Sing-box route rules."""
    rules: List[Dict[str, Any]] = []

    domains = [d for d in (group_data.get("full_domain") or []) if isinstance(d, str) and d]
    domain_suffixes = [d for d in (group_data.get("domain_suffix") or []) if isinstance(d, str) and d]
    ip_cidrs = [c for c in (group_data.get("ip_cidr") or []) if isinstance(c, str) and c]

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


def main() -> int:
    try:
        merged_doc = load_json_strict(MERGED_FILE, "merged_rules")
        ensure_custom_rules_current(merged_doc, ROOT)
        template_doc = load_json_strict(TEMPLATE_FILE, "singbox-template")
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    raw_groups = merged_doc.get("groups")
    if not isinstance(raw_groups, dict):
        print("[ERROR] 'groups' in merged_rules.json is missing or not a dict.", file=sys.stderr)
        return 1

    groups: Dict[str, Dict[str, Any]] = {
        k: (v if isinstance(v, dict) else {})
        for k, v in raw_groups.items()
    }

    RULES_OUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Export headless rule-set JSON files for every group
    for gname, gdata in groups.items():
        ruleset_doc = build_singbox_headless_ruleset(gdata)
        write_text_lf(
            RULES_OUT_DIR / f"{gname}.json",
            json.dumps(ruleset_doc, ensure_ascii=False, indent=2) + "\n",
        )

    # 2. Inject custom routing rules into template
    config: Dict[str, Any] = dict(template_doc)
    route_section = config.get("route")
    if not isinstance(route_section, dict):
        route_section = {}
        config["route"] = route_section

    existing_rules_raw = route_section.get("rules")
    existing_rules: List[Dict[str, Any]] = (
        [r for r in existing_rules_raw if isinstance(r, dict)]
        if isinstance(existing_rules_raw, list)
        else []
    )

    custom_route_rules: List[Dict[str, Any]] = []

    us_strict_groups = [
        "google_us_strict",
        "openai_us_strict",
        "anthropic_us_strict",
        "ai_other_us_strict",
        "social_us_strict",
    ]
    for g in us_strict_groups:
        target = "🇺🇸 美国强制出口"
        custom_route_rules.extend(group_to_route_rules(groups.get(g, {}), target))

    custom_route_rules.extend(group_to_route_rules(groups.get("microsoft_proxy", {}), "🚀 延迟最低代理"))

    for g in ["finance_trading", "bank_digital"]:
        custom_route_rules.extend(group_to_route_rules(groups.get(g, {}), "🏦 金融与银行分流"))

    custom_route_rules.extend(group_to_route_rules(groups.get("bank_us", {}), "🇺🇸 美国强制出口"))
    custom_route_rules.extend(group_to_route_rules(groups.get("bank_hk", {}), "🇭🇰 香港节点组"))
    custom_route_rules.extend(group_to_route_rules(groups.get("bank_uk", {}), "🇬🇧 英国银行组(GB/SG/HK)"))
    custom_route_rules.extend(group_to_route_rules(groups.get("cn_direct_override", {}), "🇨🇳 国内直连"))
    custom_route_rules.extend(group_to_route_rules(groups.get("streaming_general", {}), "🚀 延迟最低代理"))
    custom_route_rules.extend(group_to_route_rules(groups.get("global_geoip_fine", {}), "🚀 延迟最低代理"))

    insert_idx = 0
    for idx, r in enumerate(existing_rules):
        if r.get("action") == "hijack-dns" or str(r.get("port")) == "443":
            insert_idx = idx + 1

    merged_route_rules = (
        existing_rules[:insert_idx]
        + custom_route_rules
        + existing_rules[insert_idx:]
    )
    route_section["rules"] = merged_route_rules
    route_section["final"] = "🚀 延迟最低代理"

    out_profile = DIST_DIR / "singbox-smart-routing.json"
    write_text_lf(
        out_profile,
        json.dumps(config, ensure_ascii=False, indent=2) + "\n",
    )
    print(f"Built Sing-box rulesets ({len(groups)}) and profile ({out_profile}) with {len(merged_route_rules)} route rules.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
