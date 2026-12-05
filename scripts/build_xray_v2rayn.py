#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Step 3.4: Build v2rayN rule-set JSON array (compatible with 'Import from URL'
and 'Import from Clipboard') and DNS config from build-cache/merged_rules.json.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
MERGED_FILE = ROOT / "build-cache" / "merged_rules.json"
TEMPLATE_FILE = ROOT / "templates" / "v2rayn-dns-template.json"
DIST_DIR = ROOT / "dist" / "v2rayn"


def format_v2rayn_domains(group_data: Dict[str, Any]) -> List[str]:
    """Convert normalized group domain buckets into v2rayN rule-set domain entries."""
    domains: List[str] = []

    for gs in group_data.get("geosite") or []:
        if isinstance(gs, str) and gs:
            entry = f"geosite:{gs}"
            if entry not in domains:
                domains.append(entry)

    for dom in group_data.get("full_domain") or []:
        if isinstance(dom, str) and dom:
            entry = f"full:{dom}"
            if entry not in domains:
                domains.append(entry)

    for dom in group_data.get("domain_suffix") or []:
        if isinstance(dom, str) and dom:
            entry = f"domain:{dom}"
            if entry not in domains:
                domains.append(entry)

    return domains


def format_v2rayn_ips(group_data: Dict[str, Any]) -> List[str]:
    """Convert normalized group IP/GeoIP buckets into v2rayN rule-set IP entries."""
    ips: List[str] = []

    for cidr in group_data.get("ip_cidr") or []:
        if isinstance(cidr, str) and cidr and cidr not in ips:
            ips.append(cidr)

    for gi in group_data.get("geoip") or []:
        if isinstance(gi, str) and gi:
            entry = f"geoip:{gi}"
            if entry not in ips:
                ips.append(entry)

    return ips


def make_rule_item(
    remarks: str,
    outbound_tag: str,
    group_data: Dict[str, Any] | None = None,
    extra: Dict[str, Any] | None = None,
) -> Dict[str, Any] | None:
    """Create a single v2rayN rule-set object if it has match conditions."""
    item: Dict[str, Any] = {
        "remarks": remarks,
        "outboundTag": outbound_tag,
        "enabled": True,
    }
    has_condition = False

    if group_data is not None:
        domains = format_v2rayn_domains(group_data)
        ips = format_v2rayn_ips(group_data)
        if domains:
            item["domain"] = domains
            has_condition = True
        if ips:
            item["ip"] = ips
            has_condition = True

    if extra:
        for k, v in extra.items():
            if v is not None and v != "":
                item[k] = v
                has_condition = True

    return item if has_condition else None


def main() -> int:
    if not MERGED_FILE.exists():
        print(f"[ERROR] Missing {MERGED_FILE}; run scripts/fetch_and_merge.py first.", file=sys.stderr)
        return 1
    if not TEMPLATE_FILE.exists():
        print(f"[ERROR] Missing {TEMPLATE_FILE}.", file=sys.stderr)
        return 1

    DIST_DIR.mkdir(parents=True, exist_ok=True)
    merged_doc = json.loads(MERGED_FILE.read_text(encoding="utf-8"))
    groups: Dict[str, Dict[str, Any]] = merged_doc.get("groups", {})
    template_doc: Dict[str, Any] = json.loads(TEMPLATE_FILE.read_text(encoding="utf-8"))

    # Export standalone anti-leak DNS & hijack config for v2rayN
    (DIST_DIR / "v2rayn-dns.json").write_text(
        json.dumps(template_doc, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    rule_list: List[Dict[str, Any]] = []

    # 1. Block QUIC (UDP 443) to prevent streaming stutter / bypass
    quic_rule = make_rule_item(
        "阻断 QUIC (UDP 443)",
        "block",
        extra={"port": "443", "network": "udp"},
    )
    if quic_rule:
        rule_list.append(quic_rule)

    # 2. Ads / Privacy / Hijacking via Loyalsoldier geosite
    ads_rule = make_rule_item(
        "广告与隐私追踪拦截",
        "block",
        extra={"domain": ["geosite:category-ads-all"]},
    )
    if ads_rule:
        rule_list.append(ads_rule)

    # 3. LAN & Private direct
    lan_rule = make_rule_item(
        "局域网与私有地址直连",
        "direct",
        extra={"domain": ["geosite:private"], "ip": ["geoip:private"]},
    )
    if lan_rule:
        rule_list.append(lan_rule)

    # Microsoft rule overrides broad CN matching and uses direct.\n    microsoft_rule = make_rule_item(\n        "Microsoft 全家桶直连",\n        "direct",\n        group_data=groups.get("microsoft_proxy", {}),\n    )\n    if microsoft_rule:\n        rule_list.append(microsoft_rule)\n\n    # 4. CN direct override (including Binance & CN sites)
    cn_rule = make_rule_item(
        "CN 强制直连与国内 CDN 优化",
        "direct",
        group_data=groups.get("cn_direct_override", {}),
    )
    if cn_rule:
        rule_list.append(cn_rule)

    # 5. BitTorrent direct
    bt_rule = make_rule_item(
        "BT / P2P 下载直连",
        "direct",
        extra={"protocol": ["bittorrent"]},
    )
    if bt_rule:
        rule_list.append(bt_rule)

    # 6. Proxy groups in v2rayN (standard 'proxy' outboundTag)
    proxy_group_specs = [
        ("Google 全家桶代理", "google_us_strict"),
        ("OpenAI 全家桶代理", "openai_us_strict"),
        ("Anthropic 全家桶代理", "anthropic_us_strict"),
        ("AI 服务扩展代理", "ai_other_us_strict"),
        ("Microsoft 全家桶代理", "microsoft_proxy"),
        ("自媒体与社交代理", "social_us_strict"),
        ("金融与交易平台代理", "finance_trading"),
        ("美国银行代理", "bank_us"),
        ("香港银行代理", "bank_hk"),
        ("英国银行代理", "bank_uk"),
        ("数字银行代理", "bank_digital"),
        ("流媒体与开发者代理", "streaming_general"),
        ("通用海外与 GeoIP 精细化代理", "global_geoip_fine"),
    ]
    for remark, gkey in proxy_group_specs:
        r_item = make_rule_item(remark, "proxy", group_data=groups.get(gkey, {}))
        if r_item:
            rule_list.append(r_item)

    # 7. Catch-all proxy fallback for unmatched foreign traffic
    fallback_rule = make_rule_item(
        "兜底代理（未命中规则走代理）",
        "proxy",
        extra={"port": "0-65535"},
    )
    if fallback_rule:
        rule_list.append(fallback_rule)

    (DIST_DIR / "v2rayn-smart-routing.json").write_text(
        json.dumps(rule_list, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Built v2rayN rule-set array ({len(rule_list)} rules) and DNS config.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
