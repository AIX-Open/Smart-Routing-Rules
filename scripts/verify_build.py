#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Step 3.6: Automated quality gate and integrity verification for merged rules
and multi-client subscription outputs.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List

from source_freshness import ensure_custom_rules_current

ROOT = Path(__file__).resolve().parent.parent
MERGED_FILE = ROOT / "build-cache" / "merged_rules.json"
DIST_DIR = ROOT / "dist"
SUB_DIR = DIST_DIR / "subscriptions"

EXPECTED_GROUPS: List[str] = [
    "google_us_strict",
    "openai_us_strict",
    "anthropic_us_strict",
    "ai_other_us_strict",
    "microsoft_proxy",
    "social_us_strict",
    "finance_trading",
    "bank_us",
    "bank_hk",
    "bank_uk",
    "bank_digital",
    "cn_direct_override",
    "streaming_general",
    "global_geoip_fine",
]

REQUIRED_SUB_FILES: List[str] = [
    "mihomo-smart-routing.yaml",
    "singbox-smart-routing.json",
    "v2rayn-smart-routing.json",
    "v2rayn-dns.json",
    "index-base64.txt",
]

ALLOWED_V2RAYN_OUTBOUNDS = {"proxy", "direct", "block"}
MICROSOFT_STORE_DOMAINS = [
    "displaycatalog-caching.bigcatalog-frontdoor-prod.commerce.microsoft.com",
    "storeedgefd.dsx.mp.microsoft.com",
    "dl.delivery.mp.microsoft.com",
]


def check_json_file(path: Path) -> Dict[str, Any]:
    """Parse JSON file and fail loudly if invalid or empty."""
    if not path.exists() or path.stat().st_size == 0:
        raise ValueError(f"Missing or empty JSON artifact: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def check_non_empty_file(path: Path) -> str:
    """Read text file and fail loudly if missing or empty."""
    if not path.exists() or path.stat().st_size == 0:
        raise ValueError(f"Missing or empty artifact: {path}")
    return path.read_text(encoding="utf-8")


def main() -> int:
    errors: List[str] = []
    warnings: List[str] = []
    microsoft_suffixes: set[str] = set()
    microsoft_full_domains: set[str] = set()

    # 1. Verify merged_rules.json & group completeness
    try:
        merged_doc = check_json_file(MERGED_FILE)
        ensure_custom_rules_current(merged_doc, ROOT)
        groups = merged_doc.get("groups", {})
        for g in EXPECTED_GROUPS:
            if g not in groups:
                errors.append(f"Missing group in merged_rules.json: {g}")
            else:
                total = sum(len(v) for v in groups[g].values())
                if total == 0:
                    warnings.append(f"Group has 0 entries: {g}")

        microsoft_group = groups.get("microsoft_proxy", {})
        microsoft_suffixes = set(microsoft_group.get("domain_suffix", []))
        microsoft_full_domains = set(microsoft_group.get("full_domain", []))
        if not microsoft_suffixes and not microsoft_full_domains:
            errors.append("Microsoft proxy group contains no domain rules.")
        for domain in MICROSOFT_STORE_DOMAINS:
            if domain not in microsoft_suffixes:
                errors.append(f"Microsoft proxy rules missing Store domain suffix: {domain}")
    except Exception as exc:
        errors.append(str(exc))

    # 2. Verify required subscription files
    for fname in REQUIRED_SUB_FILES:
        fpath = SUB_DIR / fname
        try:
            content = check_non_empty_file(fpath)
            if fname.endswith(".json"):
                json.loads(content)
        except Exception as exc:
            errors.append(str(exc))

    # 3. Verify Mihomo profile structure & US strict policy group
    mihomo_file = SUB_DIR / "mihomo-smart-routing.yaml"
    if mihomo_file.exists():
        m_text = mihomo_file.read_text(encoding="utf-8")
        for required_token in ["proxy-groups:", "rules:", "🇺🇸 美国强制出口", "REJECT"]:
            if required_token not in m_text:
                errors.append(f"Mihomo profile missing expected token: {required_token}")
        for domain in MICROSOFT_STORE_DOMAINS:
            expected_route = f"DOMAIN-SUFFIX,{domain},🚀 延迟最低代理"
            if expected_route not in m_text:
                errors.append(f"Mihomo profile missing proxy-routed Store domain: {domain}")
        for domain in microsoft_suffixes:
            if f"DOMAIN-SUFFIX,{domain},🚀 延迟最低代理" not in m_text:
                errors.append(f"Mihomo profile missing Microsoft suffix route: {domain}")
        for domain in microsoft_full_domains:
            if f"DOMAIN,{domain},🚀 延迟最低代理" not in m_text:
                errors.append(f"Mihomo profile missing Microsoft exact-domain route: {domain}")

    # Check every Microsoft input in both standalone providers and subscription copies.
    mihomo_provider_paths = [
        DIST_DIR / "mihomo" / "rules" / "microsoft_proxy.yaml",
        SUB_DIR / "rules" / "mihomo" / "microsoft_proxy.yaml",
    ]
    for path in mihomo_provider_paths:
        try:
            text = check_non_empty_file(path)
            for domain in microsoft_suffixes:
                if f"DOMAIN-SUFFIX,{domain}" not in text:
                    errors.append(f"{path} missing Microsoft suffix: {domain}")
            for domain in microsoft_full_domains:
                if f"DOMAIN,{domain}" not in text:
                    errors.append(f"{path} missing Microsoft exact domain: {domain}")
        except Exception as exc:
            errors.append(str(exc))

    # 4. Verify Sing-box profile structure & US strict outbound
    sb_file = SUB_DIR / "singbox-smart-routing.json"
    if sb_file.exists():
        try:
            sb_doc = json.loads(sb_file.read_text(encoding="utf-8"))
            out_tags = [o.get("tag") for o in sb_doc.get("outbounds", []) if isinstance(o, dict)]
            for tag in ["🇺🇸 美国强制出口", "🚀 延迟最低代理", "🇨🇳 国内直连", "block", "direct"]:
                if tag not in out_tags:
                    errors.append(f"Sing-box profile missing outbound tag: {tag}")
            sb_rules = sb_doc.get("route", {}).get("rules", [])
            for domain in MICROSOFT_STORE_DOMAINS:
                if not any(
                    domain in rule.get("domain_suffix", [])
                    and rule.get("outbound") == "🚀 延迟最低代理"
                    for rule in sb_rules if isinstance(rule, dict)
                ):
                    errors.append(f"Sing-box profile missing proxy-routed Store domain: {domain}")
            routed_suffixes = {
                domain
                for rule in sb_rules if isinstance(rule, dict)
                if rule.get("outbound") == "🚀 延迟最低代理"
                for domain in rule.get("domain_suffix", [])
            }
            routed_full = {
                domain
                for rule in sb_rules if isinstance(rule, dict)
                if rule.get("outbound") == "🚀 延迟最低代理"
                for domain in rule.get("domain", [])
            }
            for domain in microsoft_suffixes - routed_suffixes:
                errors.append(f"Sing-box profile missing Microsoft suffix route: {domain}")
            for domain in microsoft_full_domains - routed_full:
                errors.append(f"Sing-box profile missing Microsoft exact-domain route: {domain}")
        except Exception as exc:
            errors.append(f"Sing-box JSON parse error: {exc}")

    # 4b. Verify all Microsoft rules in standalone Sing-box rule-set outputs.
    for path in [
        DIST_DIR / "singbox" / "rules" / "microsoft_proxy.json",
        SUB_DIR / "rules" / "singbox" / "microsoft_proxy.json",
    ]:
        try:
            doc = check_json_file(path)
            rules = doc.get("rules", []) if isinstance(doc, dict) else []
            suffixes = {domain for rule in rules if isinstance(rule, dict) for domain in rule.get("domain_suffix", [])}
            full_domains = {domain for rule in rules if isinstance(rule, dict) for domain in rule.get("domain", [])}
            for domain in microsoft_suffixes - suffixes:
                errors.append(f"{path} missing Microsoft suffix: {domain}")
            for domain in microsoft_full_domains - full_domains:
                errors.append(f"{path} missing Microsoft exact domain: {domain}")
        except Exception as exc:
            errors.append(str(exc))

    # 5. Verify v2rayN rule-set array & DNS config
    v2_route_file = SUB_DIR / "v2rayn-smart-routing.json"
    v2_dns_file = SUB_DIR / "v2rayn-dns.json"
    if v2_route_file.exists():
        try:
            v2_doc = json.loads(v2_route_file.read_text(encoding="utf-8"))
            if not isinstance(v2_doc, list) or len(v2_doc) == 0:
                errors.append("v2rayn-smart-routing.json must be a non-empty JSON rule array.")
            else:
                for idx, rule_item in enumerate(v2_doc):
                    if not isinstance(rule_item, dict):
                        errors.append(f"v2rayn-smart-routing.json rule[{idx}] is not an object.")
                        continue
                    tag = rule_item.get("outboundTag")
                    if tag not in ALLOWED_V2RAYN_OUTBOUNDS:
                        errors.append(
                            f"v2rayn-smart-routing.json rule[{idx}] has invalid outboundTag: {tag}"
                        )
                routed_domains = {
                    entry
                    for rule in v2_doc if isinstance(rule, dict) and rule.get("outboundTag") == "proxy"
                    for entry in rule.get("domain", [])
                }
                for domain in MICROSOFT_STORE_DOMAINS:
                    if f"domain:{domain}" not in routed_domains:
                        errors.append(f"v2rayn profile missing proxy-routed Store domain: {domain}")
                for domain in microsoft_suffixes:
                    if f"domain:{domain}" not in routed_domains:
                        errors.append(f"v2rayn profile missing Microsoft suffix route: {domain}")
                for domain in microsoft_full_domains:
                    if f"full:{domain}" not in routed_domains:
                        errors.append(f"v2rayn profile missing Microsoft exact-domain route: {domain}")
        except Exception as exc:
            errors.append(f"v2rayn-smart-routing.json error: {exc}")

    if v2_dns_file.exists():
        try:
            dns_doc = json.loads(v2_dns_file.read_text(encoding="utf-8"))
            out_protos = [o.get("protocol") for o in dns_doc.get("outbounds", []) if isinstance(o, dict)]
            if "dns" not in out_protos:
                errors.append("v2rayn-dns.json missing 'dns' protocol outbound.")
        except Exception as exc:
            errors.append(f"v2rayn-dns.json error: {exc}")

    # 6. Ensure subscription profiles and provider files are byte-for-byte copies
    # of the outputs produced from the canonical merged rules.
    artifact_pairs = [
        (DIST_DIR / "mihomo" / "mihomo-smart-routing.yaml", SUB_DIR / "mihomo-smart-routing.yaml"),
        (DIST_DIR / "singbox" / "singbox-smart-routing.json", SUB_DIR / "singbox-smart-routing.json"),
        (DIST_DIR / "v2rayn" / "v2rayn-smart-routing.json", SUB_DIR / "v2rayn-smart-routing.json"),
        (DIST_DIR / "v2rayn" / "v2rayn-dns.json", SUB_DIR / "v2rayn-dns.json"),
        (DIST_DIR / "mihomo" / "rules" / "microsoft_proxy.yaml", SUB_DIR / "rules" / "mihomo" / "microsoft_proxy.yaml"),
        (DIST_DIR / "singbox" / "rules" / "microsoft_proxy.json", SUB_DIR / "rules" / "singbox" / "microsoft_proxy.json"),
    ]
    for source, subscription in artifact_pairs:
        try:
            if not source.exists() or not subscription.exists():
                errors.append(f"Missing generated/subscription pair: {source} -> {subscription}")
            elif source.read_bytes() != subscription.read_bytes():
                errors.append(f"Subscription artifact is stale: {subscription}")
        except Exception as exc:
            errors.append(str(exc))

    # Docs describe the stable Microsoft rule layer and link the architecture map.
    try:
        mindmap = check_non_empty_file(ROOT / "docs" / "mindmap.md")
        readme = check_non_empty_file(ROOT / "README.md")
        if "microsoft_proxy" not in mindmap or "Store" not in mindmap:
            errors.append("docs/mindmap.md is missing the Microsoft/Store rule layer.")
        if "docs/mindmap.md" not in readme:
            errors.append("README.md does not link to docs/mindmap.md.")
    except Exception as exc:
        errors.append(str(exc))

    for w in warnings:
        print(f"[WARN] {w}")

    if errors:
        for e in errors:
            print(f"[ERROR] {e}", file=sys.stderr)
        return 1

    print("All build verification checks PASSED.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
