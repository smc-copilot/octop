# 企业定制登记（路径 B · WeKnora）

合入上游 Octop 新版本前，用本文件对照本分支相对上游的**源码改动**与**现场配置**。发布与回退步骤见 [RUNBOOK.md](./RUNBOOK.md)；功能说明见 [README.md](./README.md) 的「前端适配清单」。**180（正式 clone）上 WeKnora + b12 怎么操作**见 [180.md](./180.md)。

交付包中的试点记录与 Casdoor/WeKnora 登录验收见：`octop-weknora-casdoor-entry-deployment/docs/部署报告-WeKnora嵌入.md` §3.1（不在本仓库内）。

Casdoor OIDC：**禁止 JIT 自动开户**，仅 **预建工号用户** 在 **首次 OIDC 登录** 时绑定 `user_sso_identities`（细节见 **[OIDC-CASDOOR.md](./OIDC-CASDOOR.md)**）。员工账户仍由管理端 / **NocoBase 专家授权** `POST /api/users` 预建。登录页自动跳 Casdoor、WeKnora 路径 B **保持**。门户给员工登记 Agent 用的知识库 MCP（通用自定义 MCP，非目录 `kind=weknora`）见 **[MCP-PROVISION.md](./MCP-PROVISION.md)**。合上游策略：**只增路由/方法、无 migration、不改现有 PUT/PATCH 语义**（评估见该文 §9）。

## 源码改动（须合并/回归）

| 路径 | 定制内容 | 升级时注意 |
|---|---|---|
| `src/octop/infra/users/manager.py`（`resolve_or_create_sso_user`） | 禁 OIDC JIT；`preferred_username` 认领预建用户后 `upsert_sso_identity`；不把 Casdoor `name` 写入 Octop `display_name` | 合上游 SSO 时必读 [OIDC-CASDOOR.md](./OIDC-CASDOOR.md) §3、§7 |
| `src/octop/infra/auth/sso/service.py`（`_merge_userinfo_preferred_username`、`_merge_casdoor_preferred_username_from_get_user`） | 无 `preferred_username` 时先 UserInfo，失败再 Casdoor `GET /api/get-user`。Casdoor UserInfo 常 HTTP 400，必须吞掉后继续。HTTP 客户端形参必须叫 **`client`**，**禁止**叫 `httpx`（会盖掉模块，`except httpx.HTTPError` 变成 AttributeError，登录变 `INTERNAL_ERROR`） | 合上游 SSO 时对照 [OIDC-CASDOOR.md](./OIDC-CASDOOR.md) §3、§7；必跑 `test_callback_userinfo_http_error_falls_back_to_casdoor_get_user`。上游若把参数改回 `httpx` 必须再改回来 |
| `src/octop/infra/errors.py`、`src/octop/i18n/*.json` | OIDC 未预建等错误码与文案 | 与 dashboard `apiErrors` 无强制同步 |
| `dashboard/src/enterpriseUi/` | 读 `enterprise-ui/config.json`，控制知识库入口 | 与上游路由、AuthGuard 冲突时优先保留本分支 iframe 行为 |
| `dashboard/src/pages/WeKnoraEmbed/` | `/knowledge-bases` iframe 与工具条 | 同上 |
| `dashboard/src/routes/index.tsx`、`sidebarNav.tsx`、`Sidebar.tsx` | 知识库菜单与全屏路由 | 导航合并时检查 `knowledgeBasesEnabled` |
| `dashboard/src/pages/KnowledgeBases/` | 原生页保留、路由不挂载 | 勿误删；回退企业壳时上游路由可能恢复 |
| `dashboard/src/pages/Login/index.tsx` | 管理端启用 OIDC 后 `/login` 自动跳 Casdoor | 合并登录页时保留该跳转与 `?local=1` 跳过；勿加 `prompt=login` |
| `enterprise/octop-ui/publish_config.py` 及本目录模板 | 实例 `ui.env` → `config.json` 发布 | 工具脚本按企业目录整体保留 |
| `src/octop/infra/connectors/service.py`（`upsert_custom_server`） | **追加**单条自定义 MCP upsert，不整表覆盖 | 新方法放文件后部；勿改 `put_custom_servers` 替换语义 |
| `src/octop/api/routers/connectors.py`（`PUT .../custom-mcp/servers/{name}`） | 管理员 `as_user` 代员工写入一条 Streamable HTTP MCP | 紧挨现有 PATCH；勿改 `put_custom_mcp` |

历史企业个性化（同分支其他提交，合并时一并核对）：如 `AvatarDropdown`、文案等，见 `git log --oneline --grep=企业个性化` 或本分支相对 `develop` 的 diff。

## 现场配置（不进 git 默认值）

| 项 | 位置 | 说明 |
|---|---|---|
| WeKnora 嵌入地址 | `/etc/smc/octop-ui/<实例>/ui.env` → `OCTOP_WEKNORA_EMBED_URL` | 试点用 `…/api/v1/auth/oidc/start`（正式 HTTPS）；`publish_config.py` 写入 Dashboard 静态目录 |
| Casdoor | WeKnora 应用开启自动登录；与 Octop 同一 IdP | 不写进 Octop 仓库 |
| Octop 登录自动跳 OIDC | 管理端启用 OpenID Connect 即可；无构建环境变量 | `/login?local=1` 保留本地表单 |
| Octop 员工入口 URL | 必须 **HTTPS**，且与 Casdoor / WeKnora 同站（如 `*.superic.com`） | **不是产品不支持 HTTPS。** HTTP 父页 + HTTPS Casdoor 时 iframe 带不上 `casdoor_session_id`（schemeful same-site）。180 试点：`https://copilot.superic.com:8088`（证书与 nginx 在机上，不进本仓库） |
| `dashboard/public/enterprise-ui/config.json` | 仓库内保持 `{"weknoraEmbedUrl":null}` | 仅发布产物；**勿提交**实例 URL |

## 升级后最小验收

1. `ui.env` 发布 + 员工入口 `GET …/enterprise-ui/config.json` 与现场一致。
2. Octop Casdoor 登录 → 知识库 iframe 内 WeKnora 已登录（非 WeKnora `/login` 表单）。
3. 管理端已启用 OIDC：未登录访问 `/login` 自动进 Casdoor；`/login?local=1` 仍显示本地表单。
4. OIDC：预建用户首登成功、**无** `user.sso_create`；未预建用户 Casdoor 登录失败（见 [OIDC-CASDOOR.md](./OIDC-CASDOOR.md) §8）。
5. Casdoor 授权回来后 Octop **不得** `INTERNAL_ERROR`（Casdoor UserInfo 400 也必须登录成功，走 get-user）。
6. HTTPS Octop 打开知识库 iframe，WeKnora 已登录（HTTP 父页不能当通过标准）。