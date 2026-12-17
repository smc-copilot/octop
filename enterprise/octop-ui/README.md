# 企业 Dashboard · WeKnora 知识库入口（路径 B）

本目录是企业发布工具与运维模板，与 Octop Python 包、数据库、Docker 镜像分开维护。

前端适配直接改本分支的 `dashboard/` 源码，不以补丁文件回并上游主干。构建仍使用 Dashboard 现有脚本；**不要把未确认的 Vite `base` 写进构建配置**。

合入上游前对照 **[CUSTOMIZATIONS.md](./CUSTOMIZATIONS.md)**（定制文件清单、现场配置、升级验收）。Casdoor OIDC 禁 JIT、认领预建用户见 **[OIDC-CASDOOR.md](./OIDC-CASDOOR.md)**。门户代员工登记自定义 MCP（WeKnora 为案例）见 **[MCP-PROVISION.md](./MCP-PROVISION.md)**。180 上实际怎么 git pull / HTTPS / 重启、正式机怎么照抄见 **[180.md](./180.md)**。

## 配置契约

| 运维输入 | 浏览器读取 |
|---|---|
| 实例 `ui.env` 中的 `OCTOP_WEKNORA_EMBED_URL`（示例：`/etc/smc/octop-ui/<实例>/ui.env`） | 同源 `enterprise-ui/config.json`，仅含 `weknoraEmbedUrl` |

- 启用：`{"weknoraEmbedUrl":"https://…"}`
- 关闭：`{"weknoraEmbedUrl":null}`
- 发布文件模式 0644（服务用户须可读；不要保持 mkstemp 的 0600）
- Octop 进程不新增环境变量，也不读取或发布 `OCTOP_HOME/env`

## 前端适配清单（本分支）

| 位置 | 行为 |
|---|---|
| `dashboard/src/enterpriseUi/` | 用现有 `publicUrl()` 读取配置；`cache: "no-store"`；失败只关知识库入口 |
| `dashboard/src/layouts/sidebarNav.tsx`、`Sidebar.tsx` | 有效配置 AND `navAllowed(..., "knowledge-bases")` 才进入候选目录（权限见 [DEPLOYMENT.md §5](./DEPLOYMENT.md#5-知识库权限上线易忘)：模板管新建、存量改库） |
| `dashboard/src/routes/index.tsx` | 保留 `/knowledge-bases` 与 `RequirePermission`；有配置渲染 iframe，无配置走原「页面不存在」；全内容区布局 |
| `dashboard/src/pages/WeKnoraEmbed/` | 加载提示、重新加载、新标签页；不转发 `?kb=&doc=` |
| `dashboard/src/pages/KnowledgeBases/` | 原生页面与 API **保留在源码中**，本分支路由不再挂载它 |
| `dashboard/src/pages/Login/index.tsx` | 管理端启用 OIDC 后 `/login` 自动跳转 Casdoor；`?local=1` 保留本地表单 |
| `dashboard/public/enterprise-ui/config.json` | 构建默认 `null`（关闭）；实例 `ui.env` + 发布工具写入，**勿提交**实例 URL |

## 发布工具

```bash
python3 enterprise/octop-ui/publish_config.py \
  --instance sales \
  --env /etc/smc/octop-ui/sales/ui.env \
  --dashboard-dir /srv/smc/octop-ui/instances/sales/releases/ui-r1/dashboard \
  --verify-url https://octop.example.com/enterprise-ui/config.json
```

以上路径均为 **示例**。详见 [RUNBOOK.md](./RUNBOOK.md)。

## 路径 B

首次把企业 Dashboard 目录通过 systemd drop-in `BindReadOnlyPaths=` 映射到进程原本读取的包内 dashboard 目录。磁盘上的 wheel/venv 保持原版。模板见 `templates/20-enterprise-dashboard.conf`。
