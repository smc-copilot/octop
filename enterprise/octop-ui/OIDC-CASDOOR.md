# Casdoor OIDC：企业定制说明（SMC）

合入上游 Octop 新版本时，用本文对照 **OIDC 登录与开户** 相对上游的差异。路径 B（WeKnora 嵌入、登录页自动跳 Casdoor）见 [CUSTOMIZATIONS.md](./CUSTOMIZATIONS.md)；上线顺序见 [DEPLOYMENT.md](./DEPLOYMENT.md)。

**不在本文范围：** NocoBase 门户、Router 换票、Casdoor 应用授权、专家授权建户（门户仍通过 `POST /api/users` 调 Octop 管理 API，行为不变）。代员工登记自定义 MCP 见 **[MCP-PROVISION.md](./MCP-PROVISION.md)**（与 iframe 知识库菜单无关）。

---

## 1. 定制目标（一句话）

**禁止 Casdoor OIDC 自动开户（JIT）**；仅允许 **已预建、无本地密码** 的工号用户，在 **首次 OIDC 登录** 时绑定 `(oidc provider, sub)` 并登录——语义上对齐 LDAP「首登才写 `user_sso_identities`」，匹配键为 **Casdoor token 的工号用户名**，不是 LDAP 密码校验。

---

## 2. 相对上游 Octop 的行为差异

| 场景 | 上游 Octop | 本企业定制 |
|------|------------|------------|
| OIDC 回调，本地无 `(provider_id, subject)` | `resolve_or_create_sso_user` **新建用户**（`user.sso_create`） | **不创建**；尝试认领预建用户后 `upsert_sso_identity` |
| 认领规则 | 无（JIT 用 `allocate_username`） | `preferred_username` 规范化后与 **唯一** 预建用户匹配（见 §4） |
| 未预建 / 多个匹配 / 用户禁用 | 仍可能 JIT | **登录失败**（专用错误码，见 §5） |
| `sub` 已绑其他用户 | N/A（JIT 新用户） | **失败**（`SSO_IDENTITY_TAKEN`，与现有 bind 一致） |
| 已有 `(oidc, sub)` | 直接登录 | **不变** |
| Octop `username` / `display_name` | 首登可用 IdP `name` 写入 `display_name` | **不改** `username`；**不把** Casdoor `name` 写入 Octop `display_name`（登录绑定 + 再次登录都只最多补 email） |
| LDAP 登录 | 首登写 ldap 行 identity | **不变** |
| OIDC `auto_provision` 开关 | 无 | **不增加**（永不 JIT） |
| 管理端「绑定 OIDC sub」新 API | 无 | **不增加**（首登绑定） |
| 读 `employeeNo`、邮箱自动合并 | 无 / JIT 侧用 email | **不做** |

审计预期：

- 成功首登绑定：`user.sso_bind`（或与现有 `bind_sso_identity` 一致的动作名）。
- **不应再出现**新员工正常流程下的 `user.sso_create`（历史 JIT 垃圾户除外）。

---

## 3. 源码改动登记（升级必核对）

合并上游后，在下列位置恢复或复核企业逻辑；**不要**把 LDAP、邀请注册、其他 OAuth 提供商（Feishu 等）一并改掉。

| 路径 | 函数 / 区域 | 定制内容 |
|------|-------------|----------|
| `src/octop/infra/users/manager.py` | `resolve_or_create_sso_user` | 删除或绕过 JIT `user_repo.create` 循环；无 `get_by_sso` 命中时走 **认领 + `upsert_sso_identity`**，否则 `OctopError`；OIDC 路径 **不**把 IdP `name` 写入 `display_name` |
| `src/octop/infra/users/manager.py` | （新增私有方法，建议） | 如 `_resolve_oidc_provisioned_user(claims) -> UserRow`，集中认领规则，便于与上游 diff |
| `src/octop/infra/db/repos/users.py` | （可选）小查询 | 按 username 查找「可 OIDC 认领」用户（无密码、未禁用、尚无 oidc identity）；**不改表结构** |
| `src/octop/infra/errors.py` | `ErrorCode` | 新增「未预建 / 不可认领」码（名称实现时定，如 `SSO_USER_NOT_PROVISIONED`） |
| `src/octop/i18n/en.json`、`zh.json` | `errors.*` | 上述错误码用户可见文案 |
| `src/octop/infra/auth/sso/service.py` | `_merge_userinfo_preferred_username`、`_merge_casdoor_preferred_username_from_get_user`（`_exchange_claims` 调用） | 无 `preferred_username` 时先 UserInfo；仍无则 Casdoor `GET /api/get-user?userId={sub}` 取 `data.name`（应用凭据，不猜 token 里的 `name`）。UserInfo **HTTP 4xx / 网络错误必须吞掉**再走 get-user。两处 HTTP 客户端形参必须叫 **`client`**，**禁止** `httpx`：参数会盖掉 `import httpx`，`except (httpx.HTTPError, ValueError)` 变成 `AttributeError: 'Client' object has no attribute 'HTTPError'`，回调 500 `INTERNAL_ERROR`。这是源码定制，合上游后若参数名被改回去必须再改回来 |
| `tests/` | 集成或单元 | 至少：禁止 JIT、首登绑 sub、未预建失败、重复 OIDC 登录 |

**明确不纳入本定制的路径（合并时勿误伤）：**

- `dashboard/src/pages/Login/*`（自动跳 Casdoor 属 CUSTOMIZATIONS.md，与 JIT 无关）
- `src/octop/infra/auth/ldap/*`（LDAP 首登逻辑保持）
- `src/octop/api/routers/users.py` 创建用户 API（门户专家授权仍用）
- `packages` / NocoBase / octop-router

实现完成后，在本文件 §3 表末补一行 **「引入提交」** `git log -1 --oneline -- <paths>` 便于追查。

---

## 4. 认领规则（实现契约）

1. 从 OIDC claims 读取 **`preferred_username`**（字符串、trim）。ID Token 没有时先 **UserInfo** 同一字段。Casdoor `/api/userinfo` 对 Octop 带的 Bearer access_token **经常 HTTP 400**，属预期，**不是 HTTPS 不可用**；必须当失败吞掉，不得让回调变成 `INTERNAL_ERROR`。仍无且 Issuer 为 Casdoor 时，用 Octop 已配置的 **client_id + secret** 调 **`GET {issuer}/api/get-user?userId={sub}`**，将响应 **`data.name`** 写入 `preferred_username` 再认领（`sub`→工号以该 API 为准，非 ID Token 内字段猜测）。仍为空则 **失败**。不读 email local-part。
2. 规范化：与门户建户一致（建议 **小写**、与 `POST /api/users` 的 `username` 同一规则）。
3. 在本地用户表中查找 **恰好一个** 候选：
   - `password_hash` 为空（含门户 `directory=true` 预建户）；
   - 未 `disabled`；
   - 尚无 **本实例 oidc provider** 的 `user_sso_identities` 行（或与 `list_directory_reservations` 语义一致的「尚未绑定该 provider」）；
   - 用户名与步骤 2 匹配（大小写不敏感）。
4. 候选数 = 0 或 >1 → **失败**（不猜测）。
5. 候选 = 1 → `upsert_sso_identity(oidc_provider_id, subject)`，最多补 email，**不改** `username`、**不写** `display_name`，写审计，返回 `User`。
6. **绑定错了怎么改：** 同一用户、同一 oidc provider **再次绑定**会 **覆盖 subject**（表 UNIQUE `(user_id, provider_id)`）；若 subject 已被 **另一用户** 占用，则 `SSO_IDENTITY_TAKEN`，须先解绑错户再绑（运维，见 §6）。

**Casdoor 现场要求（非 Octop 代码）：** 用户 `name` / OIDC `preferred_username` 必须与 Octop `username` 一致（如 `smc-sz-hr26065`）。不一致会导致认领失败或绑错人——在 IdP 配置，不在 Octop 扩大 claim 列表。

---

## 5. 与 LDAP 模式对照（方便运维）

| | LDAP | Casdoor OIDC（本定制） |
|--|------|-------------------------|
| 预建 | 管理端 / API `directory=true` | **同上**（门户专家授权） |
| 首登写 identity | 是（ldap provider + subject） | 是（**oidc** provider + sub） |
| 认证时的匹配键 | LDAP 绑定验证过的 login name | **token 内 preferred_username**（须与预建 username 一致） |
| 自动开户 | `auto_provision=false` 时不建 | **永不自动建 OIDC 户** |

同一 `user_id` 可同时存在 ldap 与 oidc 两行 `user_sso_identities`（不同 `provider_id`）。

---

## 6. 运维要点

1. **新员工：** 门户（或管理端）先在 **对应实例** 建工号用户 → 员工 **第一次** Casdoor 登录该实例 → 自动 OIDC 绑定。无需批量插 `user_sso_identities` 脚本。
2. **多实例：** 每台 Octop 各自 DB；每台都要 **先建户**，绑定发生在 **该实例首次 OIDC 登录**。
3. **历史 JIT 垃圾用户：** 升级定制前若已有 `user.sso_create` 账号，需 **禁用/删除** 并释放 `sub` 冲突，再在正确工号户上首登或手工解绑。
4. **已 LDAP 登录过的户：** 通常已有 ldap identity；首次 OIDC 在同一 `user_id` 上 **追加 oidc 行**（若 username 一致且通过认领规则）。
5. **本地兜底：** `/login?local=1` 与管理员本地账号 **不受** 本定制影响。
6. **登错实例：** 该机无预建工号用户 → OIDC **应失败**（不是 JIT 开新户）。

---

## 7. 合上游检查清单

合并 `develop` / 上游 tag 后：

- [ ] 打开 `resolve_or_create_sso_user`，确认 **无** 对未认领用户调用 `user_repo.create` + `user.sso_create` 的路径。
- [ ] 确认认领逻辑仅作用于 **oidc** 回调使用的 provider（勿改其他 `kind`）。
- [ ] `service.py` 两处 merge 函数：形参是 `client: httpx.Client`，`except (httpx.HTTPError, ValueError)` 用的是 **模块**；不得再出现 `httpx: httpx.Client`。
- [ ] 跑 `uv run pytest tests/unit/auth/test_sso_service.py`（含 `test_callback_userinfo_http_error_falls_back_to_casdoor_get_user`）及 §3 其它企业 OIDC 测试。
- [ ] [CUSTOMIZATIONS.md](./CUSTOMIZATIONS.md) 中 OIDC 行与本文一致。
- [ ] 按 [DEPLOYMENT.md](./DEPLOYMENT.md) §2 验收：未预建 Casdoor 用户登录 **失败**；预建后首登 **成功**且审计无 `user.sso_create`；UserInfo 400 时预建用户仍能登录，页面无 `INTERNAL_ERROR`。

上游若重构 SSO（多 identity、回调拆分），优先把 **「禁 JIT + 认领」** 行为迁回 `UserManager` 同一入口，避免在 `dashboard` 或新文件复制第二套逻辑。

---

## 8. 验收用例（最小）

1. 管理 API 创建用户 `smc-sz-test01`（`directory=true`，无密码），**不**手动插 `user_sso_identities`。
2. Casdoor 对应用户 `preferred_username=smc-sz-test01`，首次 OIDC 登录 → 成功；库中存在 oidc 行；审计 **无** `user.sso_create`。
3. 无预建用户，Casdoor 登录 → 失败，界面/错误码可辨识。
4. 再次用同一 sub 登录 → 成功（走 `get_by_sso`）。
5. 预建用户已有 Octop `display_name`（或为空）时，Casdoor token 带 `name` 登录后 **显示名仍是 Octop 原值**。
6. Casdoor UserInfo 返回 HTTP 400 时，预建用户仍完成登录（走 get-user）；浏览器不得出现 `INTERNAL_ERROR`。

---

## 9. 变更记录

| 日期 | 说明 |
|------|------|
| 2026-12-14 | 定稿：全 Octop、禁 OIDC JIT、首登认领；门户不 bind API；替代 CUSTOMIZATIONS 中「已还原 / 由 NocoBase 初始化 OIDC」表述 |
| 2026-12-14 | OIDC 登录不覆盖 Octop `display_name` / `username` |
| 2026-12-17 | UserInfo HTTP 错误必须吞掉并走 get-user；HTTP 客户端形参改名为 `client`，禁止 `httpx` 遮蔽模块（否则登录 500）。**不是**产品不支持 HTTPS |