# Merge & Validation Report

- Generated at (UTC): 2026-12-07 06:16:44
- Total custom groups: 14
- Invalid entries skipped: 0
- Cross-group overlapping rules: 21

## Group Rule Counts

- `google_us_strict`: **78** (domain_suffix=46, geosite=3, ip_cidr=29)
- `openai_us_strict`: **60** (domain_suffix=41, geosite=1, ip_cidr=18)
- `anthropic_us_strict`: **24** (domain_suffix=20, full_domain=1, geosite=1, ip_cidr=2)
- `ai_other_us_strict`: **11** (domain_suffix=10, geosite=1)
- `microsoft_proxy`: **52** (domain_suffix=52)
- `social_us_strict`: **52** (domain_suffix=34, geosite=10, ip_cidr=8)
- `finance_trading`: **9** (domain_suffix=9)
- `bank_us`: **8** (domain_suffix=8)
- `bank_hk`: **8** (domain_suffix=8)
- `bank_uk`: **6** (domain_suffix=6)
- `bank_digital`: **9** (domain_suffix=9)
- `cn_direct_override`: **16** (domain_suffix=7, geoip=2, geosite=3, ip_cidr=4)
- `streaming_general`: **19** (domain_suffix=15, geosite=4)
- `global_geoip_fine`: **15** (domain_suffix=9, geoip=3, geosite=3)

## Upstream Source Counts

- `dustinwin_cdn`: 0
- `dustinwin_cn`: 0
- `loyalsoldier_cncidr`: 0
- `loyalsoldier_direct`: 0
- `blackmatrix7_chinamax`: 0
- `blackmatrix7_ads`: 489
- `blackmatrix7_adslite`: 187
- `blackmatrix7_privacy`: 11
- `blackmatrix7_hijacking`: 228
- `anti_ad`: 0

## Cross-Group Overlaps (Review Priority Order)

- `domain_suffix:arkoselabs.com` -> openai_us_strict, anthropic_us_strict
- `domain_suffix:auth0.com` -> openai_us_strict, anthropic_us_strict
- `domain_suffix:datadoghq.com` -> openai_us_strict, anthropic_us_strict
- `domain_suffix:featuregates.org` -> openai_us_strict, anthropic_us_strict
- `domain_suffix:googlevideo.com` -> google_us_strict, social_us_strict
- `domain_suffix:hcaptcha.com` -> openai_us_strict, anthropic_us_strict
- `domain_suffix:intercom.io` -> openai_us_strict, anthropic_us_strict
- `domain_suffix:intercomcdn.com` -> openai_us_strict, anthropic_us_strict
- `domain_suffix:launchdarkly.com` -> openai_us_strict, anthropic_us_strict
- `domain_suffix:recaptcha.net` -> google_us_strict, openai_us_strict, anthropic_us_strict
- `domain_suffix:sc-cdn.net` -> social_us_strict, streaming_general
- `domain_suffix:segment.io` -> openai_us_strict, anthropic_us_strict
- `domain_suffix:sentry.io` -> openai_us_strict, anthropic_us_strict
- `domain_suffix:snapchat.com` -> social_us_strict, streaming_general
- `domain_suffix:statsigapi.net` -> openai_us_strict, anthropic_us_strict
- `domain_suffix:stripe.com` -> openai_us_strict, anthropic_us_strict
- `domain_suffix:youtu.be` -> google_us_strict, social_us_strict
- `domain_suffix:youtube.com` -> google_us_strict, social_us_strict
- `domain_suffix:ytimg.com` -> google_us_strict, social_us_strict
- `geosite:google-gemini` -> google_us_strict, ai_other_us_strict
- `geosite:youtube` -> google_us_strict, social_us_strict
