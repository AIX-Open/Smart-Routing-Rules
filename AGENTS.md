# Smart-Routing-Rules · Codex 协作约定

- 以仓库根目录作为项目工作根，不要在其他目录另建重复克隆。
- 开始前查看 `git status --short --branch`；保留已有用户改动，只处理当前任务相关文件。
- 规则源维护在 `custom-rules/` 与 `upstream-cache/`；`build-cache/`、`dist/` 和 `dist/subscriptions/` 都由脚本生成，不手工改生成产物。
- `custom-rules/microsoft_proxy.txt` 中 `domain:` 表示域名后缀，`full:` 表示单个完整域名，`geosite:`、`geoip:` 和 CIDR 按解析器支持的格式使用；`#` 开头为注释。
- 先备份要改的规则、模板或构建校验文件，再按 `docs/maintenance.md` 执行完整本地构建顺序。
- 构建成功后检查 `git diff --check`、`scripts/verify_build.py` 输出和生成规则的路由目标；确认 Microsoft 规则进入代理组且无阻断动作。
- 更新 README 与维护思维导图，使架构或流程改动能被后续维护者发现。
- 只有用户明确要求时才提交并推送；推送前先检查当前分支与 `origin/main` 的差异。
