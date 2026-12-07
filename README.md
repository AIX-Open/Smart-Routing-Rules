
# Smart-Routing-Rules

基于上游规则源与自定义业务规则自动合并、校验并构建的多客户端智能路由与零泄漏 DNS 订阅方案，支持 **v2rayN (Xray-core)**、**Mihomo (Clash Meta)** 与 **Sing-box**，每 24 小时自动同步与更新。

## 🛡️ 核心分流架构

- **🔒 黄金优先级与严格锁区**：Google、OpenAI、Anthropic、其他海外 AI 与美区社交服务优先匹配美国出口策略，降低跨区风控与地区限制风险。
- **🏦 金融与分国别银行**：独立划分交易平台、数字银行及美/港/英（GB/SG/HK）等银行分流策略，避免金融业务混入通用延迟测速组引发异常校验。
- **🌐 国内直连与防泄漏 DNS**：CN 域名/IP 与私有网段直连，流媒体与通用流量走分流/延迟优选组，配合加密 DNS 与端口劫持收敛解析路径，减少 DNS 泄漏。
- **⚙️ 全自动流水线**：
  1. 定时拉取上游规则源缓存至 `upstream-cache/`
  2. 合并、清洗、去重 `custom-rules/`（含独立 Microsoft 全家桶规则）与上游规则，输出中间态与体检报告至 `build-cache/`
  3. 结合 `templates/`（Mihomo、Sing-box、v2rayN DNS 模板）构建多端规则与配置，通过质量门禁校验并回写至 `dist/` 与 `dist/subscriptions/`

## 📡 客户端接入指南

### 第一步：配置基础 Geo / Ruleset 来源（按客户端分别配置）

以下来源属于客户端全局更新源，与本仓库的路由规则订阅 URL 是不同设置。v2rayN/Xray 使用 Geo 文件；sing-box 使用 `.srs` ruleset。若只使用 v2rayN/Xray，可配置 Geo 文件来源，sing-box ruleset 来源无需配置。路由规则集来源则填写本仓库的 v2rayN JSON 订阅地址。

1. **Geo 文件来源（v2rayN / Xray 更新 `geoip.dat`、`geosite.dat`）**：

```text
[https://github.com/Loyalsoldier/v2ray-rules-dat/releases/latest/download/](https://github.com/Loyalsoldier/v2ray-rules-dat/releases/latest/download/)

```

2. **sing-box ruleset 来源（`.srs` 远程规则集）**：

```text
[https://raw.githubusercontent.com/MetaCubeX/meta-rules-dat/sing/geo/](https://raw.githubusercontent.com/MetaCubeX/meta-rules-dat/sing/geo/)

```

> v2rayN 中仅在配置 Geo 文件来源后更新 Geo 文件；sing-box ruleset 来源只供 sing-box 客户端使用。两者都不替代第二步的路由规则订阅，也不会修改 v2rayn-dns.json。

### 第二步：按核心导入本仓库配置（`main` 分支 Raw URL）

以下链接是**本仓库构建生成的规则/配置文件**，不是 Mihomo、sing-box、Xray 或 v2rayN 核心程序下载地址。请按你实际使用的核心选择对应格式；不同格式不能互相替代。

#### Mihomo / Clash Meta 核心

- **完整 Mihomo 配置（YAML）**：[mihomo-smart-routing.yaml](https://raw.githubusercontent.com/AIX-Open/Smart-Routing-Rules/main/dist/subscriptions/mihomo-smart-routing.yaml)

```text
https://raw.githubusercontent.com/AIX-Open/Smart-Routing-Rules/main/dist/subscriptions/mihomo-smart-routing.yaml
```

#### sing-box 核心

- **完整 sing-box 配置（JSON）**：[singbox-smart-routing.json](https://raw.githubusercontent.com/AIX-Open/Smart-Routing-Rules/main/dist/subscriptions/singbox-smart-routing.json)

```text
https://raw.githubusercontent.com/AIX-Open/Smart-Routing-Rules/main/dist/subscriptions/singbox-smart-routing.json
```

#### Xray 核心（通过 v2rayN 等客户端加载）

- **v2rayN / Xray 路由规则（JSON）**：[v2rayn-smart-routing.json](https://raw.githubusercontent.com/AIX-Open/Smart-Routing-Rules/main/dist/subscriptions/v2rayn-smart-routing.json)

```text
https://raw.githubusercontent.com/AIX-Open/Smart-Routing-Rules/main/dist/subscriptions/v2rayn-smart-routing.json
```
- **v2rayN DNS 配置（独立配置，按需导入）**：[v2rayn-dns.json](https://raw.githubusercontent.com/AIX-Open/Smart-Routing-Rules/main/dist/subscriptions/v2rayn-dns.json)

```text
https://raw.githubusercontent.com/AIX-Open/Smart-Routing-Rules/main/dist/subscriptions/v2rayn-dns.json
```

> v2rayN 是客户端，Xray 是它可使用的核心之一。上面的路由 JSON 是客户端规则配置，不是 Xray 核心二进制文件；DNS JSON 也需按仓库说明在 v2rayN 的相应 DNS 设置入口导入。

#### 订阅索引与构建信息

- **Base64 订阅索引**：[index-base64.txt](https://raw.githubusercontent.com/AIX-Open/Smart-Routing-Rules/main/dist/subscriptions/index-base64.txt)
- **构建清单（SHA-256 与统计）**：[BUILD_MANIFEST.md](https://raw.githubusercontent.com/AIX-Open/Smart-Routing-Rules/main/dist/BUILD_MANIFEST.md)

### 故障排查：v2rayN 切换后延迟为 -1

如果切换到本规则后 v2rayN 日志出现 `geosite-category-news` 返回 `404 Not Found`，请更新订阅并确认规则列表不再包含 `geosite:category-news`。该标签已从通用海外规则中移除。其他 `geosite-*` 下载失败时，请依据日志中的第一个 `FATAL` 错误检查对应远程规则集；后续 `context canceled` 通常是路由初始化中止后的连带错误。

### Microsoft 全家桶规则

`custom-rules/microsoft_proxy.txt` 单独维护 Microsoft Store、Windows Update、Microsoft 365、OneDrive、Outlook、Teams、Xbox、Azure 等域名。构建时，v2rayN 的该组规则使用 `proxy` 出站；Mihomo 与 sing-box 则交给配置中的 `🚀 延迟最低代理` 策略组，由客户端当前选中的节点承载。该规则不包含阻断动作；若要改为直连，应在客户端对应策略中另行调整。修改此文件后运行 Step 2 构建工作流，再更新对应客户端订阅，规则才会生效。

### 第三步：导入与启用建议

* **v2rayN / Xray**：在路由设置中导入 `v2rayn-smart-routing.json`，域名解析策略建议选择 `IPIfNonMatch`，并按需结合 `v2rayn-dns.json` 配置防泄漏 DNS 与出站标签。
* **Mihomo / Sing-box**：导入对应订阅配置后，确认节点已正常载入并匹配各地区/金融/直连策略组，建议开启 TUN / 嗅探与加密 DNS 以减少泄漏风险。

## 🧭 核心 / 内核与客户端官方入口

先区分两层：**核心（Core）负责协议连接、DNS 与规则执行；客户端（GUI）负责导入配置、选择节点和管理核心。** 有些应用内置核心，有些允许切换核心。订阅能否直接导入取决于客户端和订阅格式，请以各项目文档为准。

### 核心 / 内核（Core）

| 核心 | 主要生态 / 用途 | 官方项目 |
| --- | --- | --- |
| Mihomo（原 Clash Meta 内核） | Clash / Mihomo YAML、代理组与规则 | [MetaCubeX/mihomo](https://github.com/MetaCubeX/mihomo) |
| sing-box | 通用代理平台与配置核心 | [SagerNet/sing-box](https://github.com/SagerNet/sing-box) |
| Xray-core | v2rayN、v2rayNG 等客户端可使用的核心之一 | [XTLS/Xray-core](https://github.com/XTLS/Xray-core) |
| v2fly-core（V2Ray） | V2Ray 协议核心；与 Xray 是不同项目 | [v2fly/v2ray-core](https://github.com/v2fly/v2ray-core) |

> **v2rayN 是图形客户端，不是核心。** v2rayN 可管理 Xray、sing-box 等核心；v2rayNG 是 Android 客户端。不要把客户端仓库和核心仓库混为一谈。

### Clash / Mihomo 客户端

| 平台 | 客户端 | 官方入口 |
| --- | --- | --- |
| Windows / macOS / Linux | Clash Verge Rev | [官方 GitHub 仓库](https://github.com/clash-verge-rev/clash-verge-rev) |
| Android | Clash Meta for Android（CMFA） | [官方 GitHub 仓库](https://github.com/MetaCubeX/ClashMetaForAndroid) |
| iPhone / iPad / macOS / Apple TV | Clash Client（Apple 平台） | [官方 GitHub 仓库](https://github.com/ProjectClash/Clash-Client) |
| OpenWrt 路由器 | OpenClash | [官方 GitHub 仓库](https://github.com/vernesong/OpenClash) |
| Windows / macOS / Linux / Android | FlClash | [官方 GitHub 仓库与各平台发布](https://github.com/chen08209/FlClash) |

> “Clash OS”目前无法对应到可核实的官方独立客户端项目。如果你指的是 Clash for macOS，可使用上表中的 Clash Verge Rev、FlClash 或 Apple 平台 Clash Client。Clash iOS 对应 Clash Client。

### v2rayN / V2Ray 客户端

| 平台 | 客户端 | 官方入口 |
| --- | --- | --- |
| Windows / Linux / macOS | v2rayN | [官方 GitHub 仓库](https://github.com/2dust/v2rayN) |
| Android | v2rayNG | [官方 GitHub 仓库](https://github.com/2dust/v2rayNG) |

### sing-box 客户端

| 平台 | 客户端 / 项目 | 官方入口 |
| --- | --- | --- |
| Android | sing-box for Android | [官方 GitHub 仓库](https://github.com/SagerNet/sing-box-for-android) |
| iOS / macOS / tvOS | sing-box for Apple | [官方 GitHub 仓库](https://github.com/SagerNet/sing-box-for-apple) |
| Windows（实验性） | sing-box for Desktop | [官方 GitHub 仓库](https://github.com/SagerNet/sing-box-for-desktop) |

### Throne 客户端

| 平台 | 客户端 | 官方入口 |
| --- | --- | --- |
| Windows / macOS / Linux | Throne | [官方 GitHub 仓库](https://github.com/throneproj/Throne) |
| Android | Throne for Android | [官方 GitHub 仓库](https://github.com/throneproj/ThroneForAndroid) |

### 高端 / 付费代理客户端

以下项目通常以 Apple 平台为主，具体售价、可用地区与系统兼容性可能变化，请打开官方页面确认。它们是代理客户端/网络工具，不提供代理节点或订阅服务。

| 平台 | 软件 | 官方入口 |
| --- | --- | --- |
| macOS / iPhone / iPad / Apple TV | Surge（Mac 与 iOS/tvOS 版本分别授权） | [Surge 官方网站](https://nssurge.com/) · [iOS App Store](https://apps.apple.com/us/app/surge-5/id1442620678) |
| iPhone / iPad / Apple TV | Quantumult X | [App Store 官方页面](https://apps.apple.com/us/app/quantumult-x/id1443988620) · [官方文档](https://quantumult.app/x/) |
| iPhone / iPad / Apple TV | Loon | [App Store 官方页面](https://apps.apple.com/us/app/loon/id1373567447) · [官方文档](https://nsloon.app/docs/intro) |
| iPhone / iPad / Apple TV | Shadowrocket | [App Store 官方页面](https://apps.apple.com/us/app/shadowrocket/id932747118) |
| iPhone / iPad / Apple TV | Stash | [Stash 官方页面](https://stash.ws/ios) |

> Surge、Quantumult X、Loon、Shadowrocket 与 Stash 的链接指向官方开发者网站、文档或 App Store 条目；这些软件不是 GitHub 开源项目。App Store 搜索不到时，请核对 Apple ID 商店地区与开发者名称。

## 📁 目录结构

* `custom-rules/`：自定义分流规则文件，包括独立的 `microsoft_proxy.txt`
* `templates/`：Mihomo、Sing-box 与 v2rayN DNS 模板
* `scripts/`：合并校验、多端构建、订阅聚合与质量门禁 Python 脚本
* `.github/workflows/`：24 小时自动拉取上游与自动构建发布工作流
* `build-cache/`：中间规则清单、交集检查与合并体检报告
* `dist/` 与 `dist/subscriptions/`：各客户端构建产物与对外订阅文件

## 🧭 维护入口

项目目录、规则源、构建脚本和自动化工作流的维护约定见 [本地维护指南](docs/maintenance.md)。

仓库架构和维护路径可在 GitHub 中查看 [维护思维导图](docs/mindmap.md)。后续 Codex 会话还可读取仓库根目录的 `AGENTS.md`，直接按项目约定开展工作。

目录补充：`docs/` 保存维护说明与项目导图；`AGENTS.md` 保存仓库级 Codex 协作约定。

## 🙏 致谢

* **🌍 上游规则仓库维护者**（如 `blackmatrix7`、Loyalsoldier、DustinWin 等）：感谢长期高质量维护与高频更新的规则生态，为分流体系提供坚实基础。
* **🤖 OpenAI**：感谢 OpenAI 与 ChatGPT 在问题分析、规则排查和文档完善过程中的协助。
* **🔎 Google**：感谢稳定的基础设施、开源工具链与检索支持，助力跨平台规则调研与自动化验证落地。
* **✨ Gemini**：感谢在目录规划、合并/构建/校验脚本编写与调试、模板语法排障以及文档梳理过程中的全程协同支持。

## 🚀 后续优化与求指点

欢迎各位大佬在 Issue 或实践中指正与赐教，重点关注方向包括：

1. **🎯 节点匹配鲁棒性**：多订阅源下不同节点命名风格（国家简码、emoji、倍率标识等）对地区/银行策略组的匹配稳定性。
2. **⚡ 规则体积与客户端性能**：随规则规模增长，移动端与桌面端在内存占用、加载速度与远程规则集（SRS / Rule-Provider）之间的平衡。
3. **🧩 规则交集与兜底精细化**：高优先级锁区/银行规则与直连、通用分流之间的交集判定与兜底策略细化。
4. **🏷️ 发布与版本管理**：后续是否结合 GitHub Release / Tag 建立版本快照与变更记录。
