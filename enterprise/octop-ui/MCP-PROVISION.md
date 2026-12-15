# 代用户登记自定义 MCP（通用能力 · WeKnora 为案例）

给 **NocoBase 门户 / 管理端** 对接用：用 **Octop 管理员会话** 给 **指定员工** **upsert 一条**自定义 MCP，不整表覆盖、不自动挂 Agent。路径 B 知识库 **iframe 菜单**见 [DEPLOYMENT.md](./DEPLOYMENT.md)；OIDC 预建户见 [OIDC-CASDOOR.md](./OIDC-CASDOOR.md)。

**状态（2026-12-15）：已落地。** 对接方用管理员 JWT + **`as_username`（工号）** 调 `PUT /api/connectors/custom-mcp/servers/{name}`。给第三方开发的通用 API 说明（与 WeKnora 无关）：**[`docs/integrations/custom-mcp-upsert-api.md`](../../docs/integrations/custom-mcp-upsert-api.md)**。本文件 §4 为企业内契约；索引见 `docs/api.md`。

---

## 1. 一句话

**通用能力**：管理员 JWT + **`as_username`（工号 = Octop `username`）**，按 `server_name` 为该用户写入/更新 **一条** Streamable HTTP 自定义 MCP（url + Bearer）。  
**WeKnora 只是案例**：门户先在 WeKnora 建好端点，把 url/token 填进同一接口；Octop **不**创建 WeKnora 端点，也 **不**绑定目录连接器 `kind=weknora`。

---

## 2. 不要和这三件事搞混

| 通道 | 员工感知 | 本接口 |
|------|----------|--------|
| 侧栏「知识库」iframe | 人在浏览器里用 WeKnora 控制台 | **无关**（权限 `knowledge_bases` + 嵌入 URL + Casdoor） |
| 目录连接器 WeKnora | 专用插头：Octop 写死 3 个只读 REST 工具 | **不要用**（开通链禁止再配一份，避免聊天里两个开关） |
| 自定义 MCP | 通用口：对端暴露什么工具，勾选后 Agent 就有什么 | **本接口只干这个** |

自定义 MCP **不包含** 目录 WeKnora。两边都建，选择器里会变成两条（WeKnora 品牌图 vs 通用插头图），用户分不清。目录插头那套「Octop 写死三个只读工具」**不要**搬到本接口：工具清单、能否写入、开不开 `ask`，由 **MCP 对端（WeKnora 端点）** 决定，Octop 只透传。

聊天：**不勾选连接器则本轮不用**。开通只保证「列表里有一条」，不替用户打开开关，也不写专家 `mcp_servers`。

---

## 3. 谁调用（沿用门户建员工）

门户 **不是**员工 JWT，也 **不是**新造 Octop API Key。

现成模式（`app-plugin-enterprise-app-portal` / `OctopManagementClient`）：

1. 实例配置管理 API 地址 + **管理员用户名密码** 或 **管理员 Bearer**（环境变量）。
2. 必要时 `POST /api/auth/login` 拿到管理员 token。
3. `POST /api/users` 预建员工（`username` = 工号）；`POST /api/experts/published/{id}/install?as_username=<工号>` 给该员工装专家。

MCP 登记 **同一把管理员票**，且 **必须** `as_username=<工号>`（或兼容 `as_user=<Octop users.id>`）。漏掉目标用户会写到管理员名下，员工聊天看不见（与装专家同一类事故）。

**对接方只需工号：** SMC 里 Octop 登录名、`POST /api/users` 的 `username`、Casdoor `preferred_username`、OIDC 认领键 **同一套工号**，不必持久化 Octop 整数 id。门户若已在建户响应里缓存了 `id`，可继续用 `as_user`。

每个员工 **自己一条**（非 `shared`）：一人一 Octop 用户、一 WeKnora MCP 端点、一 Octop 自定义 MCP。

---

## 4. HTTP 契约

鉴权：Bearer（管理员）。目标用户：query **二选一**（不可同时传）：

| 参数 | 谁用 | 含义 |
|------|------|------|
| **`as_username`**（推荐） | NocoBase / 外部开通链 | 工号（对应 Octop `username`）；**本参数匹配不区分大小写**，不要求对接方与库内大小写一致。不改 Octop 登录/建户规则。 |
| `as_user` | 已有门户实现、脚本 | Octop `users.id` 整数 |

非管理员不得代他人写入。

**幂等 upsert（推荐）**

```
PUT /api/connectors/custom-mcp/servers/{server_name}?as_username={employee_id}
```

`server_name`：`[A-Za-z0-9_-]+`，同一用户下稳定键。WeKnora 案例建议固定 **`weknora`**，以便 token 轮换再 PUT 同一名字。

请求体：

| 字段 | 必填 | 说明 |
|------|------|------|
| `url` | 是 | Streamable HTTP MCP 地址 |
| `token` | 与 `headers` 至少一种 | 便利字段：写入 `Authorization: Bearer <token>` |
| `headers` | 否 | 额外请求头；若同时给 `token`，以 `token` 生成的 Authorization 为准 |
| `display_name` | 建议 | 聊天选择器展示名。WeKnora 案例：**`知识库`**（不要用 endpoint id） |
| `enabled` | 否 | 默认 `true` |
| `transport` | 否 | 默认 `streamable_http`。第一版 **不**接受 `stdio` |

**不做：** `default_open`、写入 Agent `mcp_servers`、目录 `kind=weknora`、OAuth 跳转、整表替换（现有 `PUT /api/connectors/custom-mcp` 仍给 Dashboard 用，门户开通 **不要**调它，以免冲掉该用户其它 MCP）。

响应：该用户自定义 MCP 列表（secret 脱敏，不回显 token）。同名已存在则 **覆盖** url/token/`display_name`（token 轮换走同一 PUT）。

同名与内置连接器 `mcp_server_name` / `display_name` 冲突：与现网自定义 MCP 相同，返回 `CONNECTOR_NAME_TAKEN`。

---

## 5. WeKnora 案例（门户负责取参，Octop 只收）

Octop **不**调用 WeKnora。门户（或人工）在 WeKnora 建 MCP 端点后，把下列参数交给 §4：

| 交给 Octop | 从哪来 |
|------------|--------|
| `as_username` | 工号（与 `POST /api/users` 的 `username`、Casdoor 登录名一致） |
| `server_name` | 约定 `weknora` |
| `display_name` | `知识库` |
| `url` | 端点地址，形如 `https://<WeKnora 员工入口>/mcp/<endpoint_id>` |
| `token` | 创建端点时一次性展示的 Bearer（轮换后重新 PUT） |

**工具能力不在 Octop 改造、也不在本接口里配置。** 自定义 MCP 连上之后，Agent 勾选即使用对端 `tools/list` 的全部工具。WeKnora 在「发布与集成 → MCP Server」创建端点时已有分组（检索/阅读、问答 `ask`、Wiki、写入）；开哪些、知识库范围、速率，都是 **WeKnora 端点策略**。门户若要限制普通员工，在 **建 WeKnora 端点** 时勾选即可，不要让 Octop 再做一层白名单或写入审批（那是目录连接器的设计，本接口明确不跟）。

**不要**再对该用户 `POST /api/connector-instances` 且 `kind=weknora`。

其它远程 MCP（Dify、自建等）同一 PUT，换 `server_name` / `url` / `token` / `display_name` 即可。第一版不覆盖：stdio、MCP OAuth 授权码流程。

---

## 6. 用户侧体验（验收）

1. 开通后，该员工连接器选择器 **仅一条**「知识库」（通用插头图标 + `display_name`）。不勾选则 Agent 无该 MCP 工具。
2. 专家默认 **不会**带上这条 MCP，除非有人在专家「可选连接器」里勾选（本接口不写）。
3. 侧栏 iframe 知识库菜单行为不变。
4. 目录页仍可能出现 **未连接** 的 WeKnora 卡片；有内置连接器权限的人若再手填，会与自定义 MCP 并列。开通链与运维说明禁止这样做。

---

## 7. 相对现网 API（已落地）

| 现网 | 本接口 |
|------|--------|
| `PUT /api/connectors/custom-mcp` | 仍整表替换、只写当前登录用户；门户 **不要**调它 |
| `PATCH .../servers/{name}` | 仍只改 enabled / default_open / shared |
| `PUT .../servers/{name}?as_user=` | **本接口**：单条 upsert；管理员可写目标用户 |
| `POST /api/connector-instances` | 目录插头；开通链禁止 `kind=weknora` |
| 专家 `install?as_user=` | 同一套 actor/target 语义 |

落点：`ConnectorService.upsert_custom_server`；`PUT /api/connectors/custom-mcp/servers/{server_name}`。

---

## 8. 非目标

- 在 WeKnora 创建用户、空间、模型、MCP 端点。
- 改 NocoBase 门户代码（本仓库只提供 Octop 契约；门户后接）。
- 新造服务账号 API Key。
- 自动 `default_open` 或改专家 `mcp_servers`。
- 用本接口替代 iframe 知识库菜单。
- 在 Octop 侧过滤/审批远端 MCP 工具（含写入）。工具范围由对端（WeKnora 端点等）控制。

---

## 9. 合上游：影响评估与减面

本能力按 **可回馈上游的通用管理 API** 设计，不要做成 WeKnora 专用分支逻辑。合 `feature/ver1.1.2` / 上游 `develop` 时，冲突面应明显小于 OIDC 禁 JIT（那是改 `resolve_or_create_sso_user` 主路径）。

### 9.1 原则（实现时必须遵守）

| 做 | 不做 |
|----|------|
| **只增不改语义**：新 `PUT .../servers/{name}`；现有整表 `PUT /custom-mcp`、`PATCH` enabled、`POST /connector-instances` 行为不变 | 改整表 PUT 为「合并写入」（Dashboard 依赖替换语义，门户误用才会冲数据） |
| 存储沿用用户已有 `kind=custom-mcp` 加密 bag，**无 migration** | 新表、新 `kind`、改 `catalog.json` / WeKnora 网关适配器 |
| `as_user` 抄专家安装（actor=Bearer，target=query，非管理员禁代写） | 新权限码、新服务账号、企业专用 router 挂到 `app.py`（多一处合入点） |
| domain：`ConnectorService` 增加 `upsert_custom_server`（get map → 改一条 → 走现有 `_save_custom_servers`） | 复制一份 encrypt/validate |
| `token` 在 **router** 里变成 `headers.Authorization`，再进已有 `normalize_server_spec` | 改 `custom_mcp.py` 校验核心（上游常改 OAuth/header 规范化） |
| 测试只覆盖新路由 + upsert 不删其它 server | 改连接器页 / 聊天选择器 / iframe |

前端、权限模板、`knowledge_bases`、Casdoor **零改动**。员工已有自定义 MCP（若有）仍在；upsert 同名覆盖、异名保留。

### 9.2 预计改动面（落地后写入 CUSTOMIZATIONS 表）

| 路径 | 改法 | 合上游热度 |
|------|------|------------|
| `infra/connectors/service.py` | **追加** `upsert_custom_server` | 中：该文件上游会改 OAuth/shared，把新方法放文件后部，少碰现有函数 |
| `api/routers/connectors.py` | **追加** 路由 + 小 Pydantic body；`as_user` 解析就地抄专家 6 行 | 中高：文件大、上游常改。新路由紧挨现有 `PATCH .../servers/{name}`，**不要**改 `put_custom_mcp` 函数体 |
| `docs/api.md`、连接器 OpenAPI summary | 加一行 | 低 |
| `tests/integration/test_connectors_api.py`（或新文件） | 追加 as_user / 幂等 / 不覆盖其它名 | 低 |
| `dashboard/`、`catalog.json`、`migrate.py`、OIDC、iframe | 不改 | — |

**不要**新建 `enterprise/` 下的 Python 插件绕过 `src/octop`：运行时仍走主包；企业目录只留契约文档（本文）。否则升级要维护两套入口。

### 9.3 影响评级

| 维度 | 评级 | 说明 |
|------|------|------|
| 数据库 / 重启 | **无** | 无 schema；写入后走现有 `_schedule_connector_reload`，与 Dashboard 保存 MCP 相同 |
| 现网员工聊天 / iframe | **无**（未调新 API 前） | 纯增量路由，默认无调用则无行为变化 |
| Dashboard 连接器页 | **无功能回归** | 列表 API 形状不变；多出来的 server 与手工添加的自定义 MCP 同类 |
| 与上游 custom MCP OAuth | **低** | upsert 走 `merge_preserved_oauth`；WeKnora 案例用 Bearer header，不写 `oauth` blob |
| 合入冲突 | **中** | 集中在 `connectors.py` / `service.py`。比 SSO `manager.py` 低，比「只加 enterprise 文档」高 |
| 若上游先做了「单条 PUT」 | **可替换** | 我们的路由应对齐其路径；保留 `as_user`。门户只依赖 §4 契约，不依赖函数名 |

### 9.4 升级时核对（有代码之后）

1. `git diff upstream -- src/octop/infra/connectors/service.py src/octop/api/routers/connectors.py`：应几乎只有 **新增符号**，现有 `put_custom_mcp` / `patch_custom_mcp_server` 无行为 diff。
2. 上游若移动 custom-mcp 路由或改 `validate_servers_map`：只改 upsert 的调用点，不改契约。
3. 验收：管理员 `as_user` PUT 后，目标用户 `GET /connectors/custom-mcp` 能看到该 name；管理员自己的 MCP 列表 **没有** 这条；同用户另一个 name 仍在；整表 PUT、PATCH、目录 `weknora` 实例创建的既有测试仍绿。
4. **不必**为该功能回归 iframe / Casdoor（通道独立）。

### 9.5 和本分支其它定制的关系

| 定制 | 合上游 | 与 MCP 开通 |
|------|--------|-------------|
| OIDC 禁 JIT（`users/manager.py`） | **高**，登录主路径 | 无关；MCP 只认已有 `as_user` id |
| 知识库 iframe / Login 跳转 | **高**（dashboard 导航） | 无关 |
| 本 API | **中**，连接器增量 | 可单独合、可单独回退（删路由即可；已写入的 custom-mcp 行仍合法） |

回退：去掉新路由与 `upsert_custom_server`。已开通员工的 MCP 仍是普通自定义 MCP，可用 Dashboard 整表 PUT 管理，不必 migration down。
