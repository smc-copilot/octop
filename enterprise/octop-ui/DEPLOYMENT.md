# 企业试点上线手册（Casdoor 统一登录 + WeKnora 知识库菜单）

面向**上线与现网运维**：按顺序核对环境、发布配置、验收。源码改了什么、合上游留痕见 **[CUSTOMIZATIONS.md](./CUSTOMIZATIONS.md)**；路径 B 绑定与 publish 细节见 **[RUNBOOK.md](./RUNBOOK.md)**。**180 是正式 clone，和正式一样。** 本次更新 = **WeKnora 集成 + b12**，在这种机器上怎么 git / HTTPS / `uv sync` / 重启，见 **[180.md](./180.md)**（不要靠聊天记录）。现场更长说明与历史试点记录见交付包 **`octop-weknora-casdoor-entry-deployment/docs/部署报告-WeKnora嵌入.md`**（与本手册互补，不重复背调方案全文）。

**不要**再部署交付包里的 **`weknora-web-gateway/`**（Nginx 注入 `entry.js` / 自动跳 Casdoor 脚本）。现标准：Dashboard 源码 + `enterprise-ui/config.json` + 管理端 OIDC。

侧栏 iframe「知识库」与 **Agent 勾选 MCP 搜库** 不是同一通道。后者（管理员 `as_user` 登记自定义 MCP）见 **[MCP-PROVISION.md](./MCP-PROVISION.md)**；本手册不覆盖开通调用细节。

---

## 1. 上线前要齐的件

| 类别 | 必须 |
|------|------|
| Octop | 带本分支企业改动的构建（含 `enterpriseUi`、`WeKnoraEmbed`、登录页自动跳 Casdoor）；`OCTOP_PUBLIC_BASE_URL` 与员工浏览器入口一致 |
| Casdoor | 独立应用：**Octop**（回调 `…/api/auth/oidc/callback`）、**WeKnora**（回调与 WeKnora 配置一致）；两应用同一 Casdoor |
| WeKnora | 员工可访问的 HTTPS（或试点 HTTP）入口；`frame-ancestors` 含 Octop 员工 Origin；嵌入用 **`/api/v1/auth/oidc/start`**，不要裸业务页 |
| 静态配置 | 每实例一份 **`ui.env`** + 对该实例 **`dashboard` 目录** 执行 `publish_config.py`（见 §4） |
| 账号 | 门户/管理端 **先预建** 工号用户；Casdoor OIDC **不自动开户**（见 [OIDC-CASDOOR.md](./OIDC-CASDOOR.md)）。`/login` 自动跳 Casdoor |

---

## 2. Octop：Casdoor OIDC（统一登录）

1. 管理端 → SSO → **OpenID Connect**：Issuer、Client ID/Secret、启用；`OCTOP_PUBLIC_BASE_URL` 与 Casdoor 里 redirect 一致。
2. 管理端启用 OIDC 后，访问 `/login` 自动跳转 Casdoor（与「使用 … 继续」同源）。运维/本地兜底：`/login?local=1` 保留用户名密码表单。
3. Casdoor OIDC 行为以 **[OIDC-CASDOOR.md](./OIDC-CASDOOR.md)** 为准：**禁止 JIT**；员工须已存在 Octop 用户（NocoBase 专家授权或管理端创建），**首次** Casdoor 登录绑定 OIDC identity。
4. Casdoor 用户 OIDC **`preferred_username`** 须与 Octop **`username`** 一致（工号）。

**验收（Octop 单独）**

- 启用 OIDC 且构建开了自动跳：访问 `/login` 自动进 Casdoor。
- `/login?local=1` 仍有本地表单。
- 未预建用户 Casdoor 登录 **失败**；预建用户首登成功，审计 **无** `user.sso_create`。

---

## 3. Casdoor / WeKnora（iframe 内单点）

Octop **不向 iframe 传 JWT**。WeKnora 会话靠：**同一 Casdoor 会话** + WeKnora 应用 **自动登录（enableAutoSignin）**。

| 项 | 要求 |
|----|------|
| WeKnora 应用 | Casdoor 上开启自动登录；回调 URL 与 WeKnora 部署一致 |
| 嵌入 URL | `OCTOP_WEKNORA_EMBED_URL` 填 **`https://<weknora>/api/v1/auth/oidc/start`**（路径与现网一致，须员工浏览器可访问） |
| 嵌入安全 | Octop **必须 HTTPS**（与 Casdoor / WeKnora 同站，如 `*.superic.com`）；WeKnora 嵌入地址也须 HTTPS；检查 `frame-ancestors` / `frame-src`、Cookie `SameSite` |
| 反例 | `X-Frame-Options: SAMEORIGIN` 或缺少 `frame-ancestors` 会导致 iframe 白屏或一直登录页。**HTTP Octop + HTTPS Casdoor** 时 iframe 卡在 Casdoor authorize（schemeful same-site，cookie 不进 iframe），**不是**产品不能用 HTTPS |

---

## 4. WeKnora 菜单：`ui.env` 与 publish

真源是实例 **`ui.env`**，浏览器读同源 **`enterprise-ui/config.json`**。Git 只提交 **`config.example.json`**，**不要提交**实例 `config.json`。

1. 准备实例文件，例如 `/etc/smc/octop-ui/<实例>/ui.env`：

```text
OCTOP_WEKNORA_EMBED_URL=https://kb.example.com/api/v1/auth/oidc/start
```

2. 对该中心**正在对外提供页面**的 Dashboard 静态根目录发布（不是只改 Git 工作区）：

```bash
python3 enterprise/octop-ui/publish_config.py \
  --instance <实例> \
  --env /etc/smc/octop-ui/<实例>/ui.env \
  --dashboard-dir /path/to/serving/dashboard \
  --verify-url https://<员工入口>/enterprise-ui/config.json
```

3. 若用 systemd **BindReadOnlyPaths** 挂载企业 dashboard，首次挂载见 [RUNBOOK.md](./RUNBOOK.md)。**日常只改 URL**：改 `ui.env` → 再 publish → 员工刷新；**不必**重建前端、**不必**重启 Octop（除非改了绑定目录或 unit）。

4. 关闭知识库入口：将变量清空或设为无效 URL 后 publish（或发布 `weknoraEmbedUrl: null`）。

**验收（配置）**

- `GET https://<员工入口>/enterprise-ui/config.json` 返回 JSON，`weknoraEmbedUrl` 为上面的 `oidc/start` 绝对地址。
- 无配置或 `null` 时侧栏无「知识库」，`/knowledge-bases` 为页面不存在。

---

## 5. 知识库权限（上线易忘）

除 §4 的 `weknoraEmbedUrl` 外，侧栏还要求用户持有 **`knowledge_bases` 或 `knowledge_settings`**（`role=admin` 除外）。登录与接口鉴权**只读**表 **`users.permissions`**；**角色管理**里的模板**不会**在运行时自动合并，改模板也**不会**静默更新老用户。

### 5.1 角色模板 → 仅针对以后新建的用户

1. 在 **角色管理** 中维护员工默认角色（多为内置 **`user`**，或门户建户引用的自定义角色），勾选 **`knowledge_bases`**（需要改嵌入相关设置时再勾 **`knowledge_settings`**）。
2. 模板只在 **建户 / 换角色且未单独改权限勾选 / 邀请注册** 时，把权限**拷贝**进 `users.permissions`。
3. **以后**通过门户或 `POST /api/users` 开户、且请求里**未**单独传 `permissions` 时，新员工会自带知识库权限。

改角色模板**不能**替存量用户开通知识库。

### 5.2 存量（历史）用户 → 改数据库

1. 已在实例库中的用户，须在 **`users.permissions`** 上开通（例如在 JSON 数组中追加 **`knowledge_bases`**）；**不要**指望只改角色模板或让用户重新登录 Casdoor。
2. **推荐**：在该实例 **PostgreSQL** 上执行**一次性**批量更新（先在克隆库验证；排除 `role=admin` 与已 `disabled` 用户；注意 permissions 为 JSON，追加时去重）。
3. **若直接改库**：执行后 **重启该实例 Octop**（示例：`systemctl --user restart octop.service`），进程内存中的用户权限才会与库一致；员工 **刷新页面** 后见菜单。
4. **若走管理端用户管理**逐个勾选：走 API 会同时更新内存，**不必**重启，但不适合几百人。
5. **不要**用「全员批量换角色」代替加权限——保存时可能用模板**覆盖**该用户原有权限差异。

### 5.3 生效方式对照

| 改法 | 数据库 | 进程内存 | 员工侧 |
|------|--------|----------|--------|
| 管理端 → 用户 → 权限 | 立即 | 立即 | 刷新页面 |
| SQL 改 `users.permissions` | 立即 | 仍为旧值 | 重启 Octop 后刷新 |

用户批量接口（启用/禁用/配额等）**不含**改权限。

---

## 6. 员工入口 Nginx

- **仅反向代理**到该中心 Octop 监听端口（示例：`8091 → 127.0.0.1:18088`）。
- **不要** include 旧网关的 `sub_filter`、`gateway-params.js`、`octop-casdoor-auto-login.js`、`/_weknora/*.js`。
- `Host`、`X-Forwarded-*` 与 `OCTOP_PUBLIC_BASE_URL`、Casdoor 回调域名一致。

---

## 7. 推荐上线顺序

180 与正式同构。本次 **WeKnora 集成 + b12** 的操作顺序以 **[180.md](./180.md)** 为准。

1. 部署 Octop 构建并确认健康检查、`/api/auth/oauth/status` 中 OIDC 已启用。
2. 配置 Casdoor Octop 应用。
3. 验证 `/login` 自动进 Casdoor；`/login?local=1` 有本地表单。
4. publish **`weknoraEmbedUrl: null`**，确认原功能不受影响、知识库入口隐藏。
5. **角色管理**：员工默认角色模板勾选 **`knowledge_bases`**（§5.1，管**以后**新建用户）。
6. **存量用户**：按 §5.2 在实例库批量追加 **`knowledge_bases`**，**重启 Octop**（或管理端逐个改）。
7. 配置 WeKnora + Casdoor 自动登录；填写 `OCTOP_WEKNORA_EMBED_URL` 为 `oidc/start`；publish。
8. 已登录 Octop 的用户打开 **知识库**，iframe 内为 WeKnora 业务页（非 WeKnora 独立登录表单）。
9. 记录实例 `ui.env` 路径、dashboard 目录、员工 URL、Casdoor 应用名（便于值班）。

---

## 8. 上线验收总表

| # | 检查项 | 通过标准 |
|---|--------|----------|
| 1 | Octop OIDC | `/login` 自动进 Casdoor 并能登录 |
| 2 | 登录页 | `/login?local=1` 有本地表单 |
| 3 | config.json | 与 `ui.env` 一致，员工入口可 GET |
| 4 | 知识库菜单 | `weknoraEmbedUrl` 有效且用户 `permissions` 含 `knowledge_bases` 或 `knowledge_settings`（见 §5）；无配置时隐藏 |
| 5 | iframe | 已登录 Octop 后打开知识库，WeKnora 已登录态 |
| 6 | 新标签 | 工具条「新标签页打开」可单独打开同一 WeKnora 地址 |

---

## 9. 常见上线问题

| 现象 | 优先查 |
|------|--------|
| `/login` 不自动跳 Casdoor | 管理端 OIDC 是否启用；前端是否为本分支构建 |
| `config.json` 403 | publish 文件权限须 **0644**（见 RUNBOOK） |
| 有 embed 配置但无「知识库」菜单 | §5：用户行 `permissions` 是否含 `knowledge_bases`/`knowledge_settings`；SQL 改库后是否重启 Octop |
| 改了角色模板老用户仍无菜单 | 正常；存量须 §5.2 改库，模板只影响新建/换角色拷贝 |
| iframe 一直 WeKnora 登录页 | `weknoraEmbedUrl` 是否 `oidc/start`；Casdoor 自动登录；是否已有 Casdoor 会话 |
| iframe 卡在 Casdoor authorize | Octop 员工入口是否 **HTTPS**、是否与 Casdoor 同站；HTTP 父页不能当试点通过 |
| Casdoor 回调后 `INTERNAL_ERROR` | 源码定制：`service.py` 客户端参数不得叫 `httpx`（见 [OIDC-CASDOOR.md](./OIDC-CASDOOR.md) §3）。合上游后若复发，先对这两处函数 |
| iframe 空白 | 混合内容（HTTPS Octop + HTTP WeKnora）、`frame-ancestors`、浏览器第三方 Cookie |

---

## 10. 延伸阅读（非本文件职责）

| 文档 | 用途 |
|------|------|
| [RUNBOOK.md](./RUNBOOK.md) | systemd 绑定、试点核对、改址与回退 |
| [README.md](./README.md) | `config.example.json` 契约、前端文件清单 |
| [CUSTOMIZATIONS.md](./CUSTOMIZATIONS.md) | 定制源码列表、合上游 diff |
| [180.md](./180.md) | 正式 clone 上：WeKnora 集成 + b12 怎么操作 |
| `octop-weknora-casdoor-entry-deployment/docs/部署报告-WeKnora嵌入.md` | 完整部署报告、§5 现网 Nginx、历史试点数据 |