# Smart-Routing-Rules 维护思维导图

```mermaid
mindmap
  root((Smart-Routing-Rules))
    数据源
      upstream-cache
        Loyalsoldier geo 数据
        MetaCubeX rulesets
        blackmatrix7 广告与隐私
        其他上游仓库
      custom-rules
        AI 与地区策略
        银行与金融
        中国直连覆盖
        microsoft_proxy
          Store 目录与 CDN
          Windows Update 与 Microsoft 365
          OneDrive SharePoint Outlook Teams
          Xbox Azure 与开发工具
          代理策略 无阻断规则
    合并与检查
      scripts/fetch_and_merge.py
        解析 domain full CIDR geosite geoip
        规范化 去重
        生成 merged_rules.json
        输出合并与交集报告
      scripts/source_freshness.py
        SHA-256 记录自定义规则源
        拒绝过期 merged_rules 缓存
      scripts/verify_build.py
        组完整性与源文件新鲜度
        Microsoft 全量规则跨客户端覆盖
        订阅副本与构建产物一致
    客户端构建
      templates
        mihomo-template.yaml
        singbox-template.json
        v2rayn-dns-template.json
      scripts/build_mihomo.py
      scripts/build_singbox.py
      scripts/build_xray_v2rayn.py
      scripts/build_subscriptions.py
      dist
        Mihomo YAML 与规则提供器
        Sing-box JSON 与规则集
        v2rayN 路由与 DNS JSON
        订阅索引与 SHA-256 清单
    自动化
      pull-upstream.yml 每日 02:00 UTC
      build-and-release.yml 每日 02:30 UTC
      上游成功后触发构建
      main 规则/脚本/模板变更触发
      workflow_dispatch 手动运行
      提交 upstream-cache build-cache dist
    日常维护
      先查 git status 与 diff
      备份规则 模板 脚本
      执行完整本地构建
      查看报告与订阅产物
      git diff --check
      按授权提交并推送
    故障排查
      定位客户端与规则命中
      查 DNS 与代理出口
      核对域名是否进目标组
      对比构建清单与远端工作流
```

各步骤细节见 [本地维护指南](maintenance.md)。
