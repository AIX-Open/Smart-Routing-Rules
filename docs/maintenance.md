# 本地维护指南

## 统一工作目录

仓库统一放在当前 Windows 用户的 `Documents/Codex/projects/Smart-Routing-Rules`。后续 Codex 会话直接以仓库根目录为工作目录，不需要重新搜索其他副本。

## 目录与数据流

| 路径 | 用途 | 修改方式 |
| --- | --- | --- |
| `custom-rules/` | 项目自定义分流源，按组存放纯文本规则 | 手工维护；变更前备份 |
| `upstream-cache/` | 定时拉取的上游规则、geo 数据与拉取报告 | 由 Step 1 工作流更新 |
| `scripts/fetch_and_merge.py` | 解析自定义规则和上游缓存，规范化、去重并产出合并报告 | 按需维护解析逻辑 |
| `build-cache/` | 合并规则 JSON 与质量/交集报告 | 自动生成，不手工编辑 |
| `templates/` | Mihomo、Sing-box、v2rayN DNS 配置模板 | 修改前备份并检查对应构建器 |
| `scripts/build_*.py` | 生成 Mihomo、Sing-box、v2rayN 规则和订阅 | 生成路径相对仓库根目录 |
| `dist/` | 客户端配置、规则集、订阅索引与构建清单 | 自动生成，不手工编辑 |
| `.github/workflows/` | 上游拉取和构建/发布自动化 | 修改后检查触发器、权限与任务顺序 |
| `docs/` | 维护流程和项目思维导图 | 与架构或流程更新同步 |

## 规则约定

- `domain:example.com` 规范化为 `domain_suffix`，包含根域及其子域；`full:host.example.com` 表示精确主机名。
- `geosite:`、`geoip:`、IPv4/IPv6 CIDR 由 `fetch_and_merge.py` 规范化；空行和以 `#` 开头的注释会忽略。
- Microsoft 规则位于 `custom-rules/microsoft_proxy.txt`。Mihomo/Sing-box 指向 `🚀 延迟最低代理`，v2rayN 指向 `proxy`；不添加 `REJECT` 或其他阻断动作。
- 保留具体服务主机名和合理的根域后缀；避免不必要的全局 IP 规则或影响无关业务的宽泛阻断。

## 上游规则取舍

Microsoft 规则采用一份跨客户端的规范化域名源，并在构建时转换格式。参考 [Blackmatrix7 Microsoft 列表](https://github.com/blackmatrix7/ios_rule_script/blob/master/rule/Clash/Microsoft/Microsoft.list) 的域名/后缀去重与 [规则说明](https://github.com/blackmatrix7/ios_rule_script/blob/master/rule/Clash/Microsoft/README.md) 的 classical provider 用法；参考 [Loyalsoldier/v2ray-rules-dat](https://github.com/Loyalsoldier/v2ray-rules-dat) 将代理、直连和拒绝规则分层维护的思路；并沿用 [MetaCubeX/meta-rules-dat](https://github.com/MetaCubeX/meta-rules-dat) 生态的规则数据转换思路。这里只纳入 Microsoft Store、身份认证、Windows/M365、协作、Xbox 与 Azure/开发服务所需域名，不机械复制上游大型全集；此组仅走代理，不包含拒绝动作。

## 本地构建与验证

在仓库根目录使用 Python 3.12（脚本仅使用标准库）：

```powershell
py -3 scripts/fetch_and_merge.py
py -3 scripts/build_mihomo.py
py -3 scripts/build_singbox.py
py -3 scripts/build_xray_v2rayn.py
py -3 scripts/build_subscriptions.py
py -3 scripts/verify_build.py
git diff --check
```

构建器依次从 `custom-rules/`、`upstream-cache/` 生成 `build-cache/`，再读取 `templates/` 生成 `dist/`，最后聚合到 `dist/subscriptions/` 并更新 SHA-256 清单。`fetch_and_merge.py` 会记录全部自定义 `.txt` 规则源的 SHA-256；各客户端构建器和最终校验器都会比对当前源文件，发现合并缓存过期即停止构建并提示先重新合并。校验器还逐条核对 Microsoft 输入规则是否进入 Mihomo、Sing-box、v2rayN 主配置、规则集及订阅副本。不要跳过合并步骤，也不要只检查单个客户端产物。

## GitHub 自动化

- `pull-upstream.yml` 每日 02:00 UTC 拉取上游数据并提交 `upstream-cache/`，也支持 `workflow_dispatch`。
- `build-and-release.yml` 每日 02:30 UTC 构建、在 Step 1 成功后运行，也会在 `main` 上的 `custom-rules/`、`scripts/`、`templates/`、`docs/` 或维护入口变更时触发；路径过滤不匹配 `build-cache/` 与 `dist/`，因此自动提交产物不会循环触发构建。每次都执行合并、各客户端构建、订阅聚合和质量门禁。
- 两个工作流通过 `contents: write` 提交生成变更。更新工作流时确保 Step 2 只在上游工作流成功后继续。

## 日常维护建议

1. 先运行 `git status --short --branch` 和 `git diff`，确认分支、工作区和改动边界。
2. 修改规则、模板或构建脚本前在同目录保存临时 `.bak`；验证成功后清理备份。
3. 运行完整构建与质量门禁，检查关键域名在合并 JSON、Mihomo/Sing-box/v2rayN 产物和订阅中均存在。
4. 查看 `build-cache/MERGE_REPORT.md`、`upstream-cache/PULL_REPORT.md` 和 `dist/BUILD_MANIFEST.md`，检查无效条目、交叉组重叠、文件数与摘要变化。
5. 最后复核 `git diff --check`、`git status`、提交内容和远端差异；提交/推送按任务授权执行。
