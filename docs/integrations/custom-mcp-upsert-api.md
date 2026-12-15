# Custom MCP upsert API（第三方对接）

面向外部系统的 HTTP 接口：在 **不替换该用户全部 MCP 配置** 的前提下，为指定 Octop 用户 **新增或更新一条** Streamable HTTP 自定义 MCP 连接。

**Base URL**：由部署方提供，下文记为 `{base}`（例如 `https://octop.example.com`）。**不要**在 `{base}` 末尾加 `/`（Postman 里 `{{baseUrl}}/api/...` 会变成 `//api/...`，180 上对登录会返回 `405 Method Not Allowed`）。路径均相对于 `{base}`，且以 `/api` 为前缀。

---

## 1. 能力说明

| 会做 | 不会做 |
|------|--------|
| 按稳定键 `server_name` 对该用户 **upsert** 一条 MCP（同名再次调用即覆盖 url/token 等） | 整表覆盖用户的自定义 MCP（请勿调用 `PUT /api/connectors/custom-mcp`） |
| 把 `token` 存成请求头 `Authorization: Bearer …` | 自动挂到 Agent、不修改专家 `mcp_servers` |
| 管理员代 **已存在** 的用户写入 | 创建 Octop 用户、OAuth 授权流程、stdio 本地进程 MCP |

用户在聊天里使用该 MCP 前，仍需在界面中 **勾选对应连接器**（除非该用户另行配置了 `default_open`，本接口不设置该项）。

远端 MCP 暴露哪些工具由 **MCP 服务端** 决定；Octop 不在此接口做工具白名单。

---

## 2. 鉴权

使用 **Octop 管理员** 访问令牌。

```http
POST /api/auth/login HTTP/1.1
Host: octop.example.com
Content-Type: application/json

{
  "username": "octop-admin",
  "password": "YourAdminPassword"
}
```

成功响应示例：

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "Bearer",
  "expires_in": 604800,
  "user": {
    "id": 1,
    "username": "octop-admin",
    "role": "admin",
    "display_name": "管理员"
  }
}
```

后续业务请求在请求头携带 `access_token`：

```http
Authorization: Bearer <access_token>
```

业务接口需要有效 JWT；无效或缺失返回 `401`，`error.code` 一般为 `AUTH_FAILED`。

---

## 3. 接口定义

### `PUT /api/connectors/custom-mcp/servers/{server_name}`

**作用**：为目标用户插入或更新名为 `{server_name}` 的一条自定义 MCP。

#### 路径参数

| 名称 | 类型 | 说明 |
|------|------|------|
| `server_name` | string | 该用户下的稳定键，仅允许 `[A-Za-z0-9_-]+`。同一用户下再次 PUT 相同名称即 **幂等更新**（适合 token 轮换）。 |

#### Query 参数（目标用户，二选一）

调用方为用户开通资源时，**必须** 指定要写入的 Octop 用户；省略时写入 **当前令牌对应用户**（通常为管理员自身，开通场景请勿省略）。

| 参数 | 类型 | 推荐 | 说明 |
|------|------|------|------|
| `as_username` | string | **是** | 用户在 Octop 的登录名（很多企业里与工号一致）。**匹配不区分大小写**（`E10001` 与 `e10001` 等价）。 |
| `as_user` | integer | 可选 | Octop 内部用户 id（`users.id`）。与 `as_username` **不可同时传**。 |

非管理员使用 `as_username` / `as_user` 指向他人时返回 `403`，`error.code` 为 `FORBIDDEN`。

目标用户须已存在（一般由 `POST /api/users` 预建）；不存在返回 `404`。

#### 请求体（JSON）

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `url` | string | 是 | Streamable HTTP MCP 地址（须满足 Octop 对自定义 MCP URL 的校验，通常为 HTTPS）。 |
| `token` | string | 与 `headers` 至少其一 | 写入 `Authorization: Bearer <token>`。 |
| `headers` | object | 否 | 额外 HTTP 请求头。若同时提供 `token`，以 `token` 生成的 `Authorization` 为准。 |
| `display_name` | string | 建议 | 聊天连接器列表中的展示名，最长 64 字符。 |
| `enabled` | boolean | 否 | 默认 `true`。 |
| `transport` | string | 否 | 默认 `streamable_http`。传 `stdio` 或其它值返回 `400`。 |

#### 响应与错误码

成功时为 `200 OK`，响应体为 `{"servers":{...}}`：`servers` 为目标用户 **全部** 自定义 MCP（不仅本条），凭证已脱敏。完整成功/失败 HTTP 报文见 **§4.5、§4.6**。

| HTTP | `error.code`（示例） | 含义 |
|------|----------------------|------|
| 400 | `CONNECTOR_INVALID_CREDENTIALS` | 缺少 `token`/`headers`、非法 `transport`、URL 不合法等 |
| 400 | `SLASH_BAD_ARGS` | 同时传了 `as_user` 与 `as_username` |
| 401 | `AUTH_FAILED` | 未登录或令牌无效 |
| 403 | `FORBIDDEN` | 非管理员代他人写入 |
| 404 | `NOT_FOUND` | `as_username` / `as_user` 对应用户不存在 |
| 409 | `CONNECTOR_NAME_TAKEN` | `display_name` 与同用户其它连接器显示名冲突 |
| 409 | `SLASH_BAD_ARGS` | 多个用户的 `username` 仅大小写不同，无法唯一解析 |

`error.message` 可能随语言环境本地化；对接逻辑请以 `error.code` 为准。

---

## 4. 报文示例（HTTP 原文）

以下 `Host`、域名、token 均为示例；对接时替换为部署方提供的 `{base}` 与真实凭证。

### 4.1 登记 MCP（推荐：`as_username` + `token`）

```http
PUT /api/connectors/custom-mcp/servers/knowledge-base?as_username=10086 HTTP/1.1
Host: octop.example.com
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
Content-Type: application/json

{
  "url": "https://mcp.vendor.com/mcp/sess_abc123",
  "token": "mcp-access-token-from-vendor",
  "display_name": "企业知识库",
  "enabled": true
}
```

说明：`server_name` 为路径中的 `knowledge-base`；`as_username` 与工号大小写不必与库内完全一致（匹配不区分大小写）。

### 4.2 登记 MCP（自定义 `headers`，不用 `token` 字段）

```http
PUT /api/connectors/custom-mcp/servers/analytics-mcp?as_username=e10001 HTTP/1.1
Host: octop.example.com
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
Content-Type: application/json

{
  "url": "https://analytics.example.com/mcp",
  "headers": {
    "Authorization": "Bearer vendor-issued-jwt",
    "X-Tenant-Id": "tenant-42"
  },
  "display_name": "分析平台 MCP"
}
```

若请求体 **同时** 包含 `token` 与 `headers.Authorization`，以 `token` 生成的 `Authorization: Bearer <token>` 为准（会覆盖 `headers` 里同名键）。

### 4.3 登记 MCP（使用 `as_user`，可选）

仅在贵司已保存 Octop 内部用户 id 时使用；与 `as_username` **不要同请求并存**。

```http
PUT /api/connectors/custom-mcp/servers/crm-mcp?as_user=23 HTTP/1.1
Host: octop.example.com
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
Content-Type: application/json

{
  "url": "https://crm.example.com/mcp",
  "token": "crm-mcp-secret",
  "display_name": "CRM"
}
```

### 4.4 最小请求体（仅必填）

```http
PUT /api/connectors/custom-mcp/servers/partner-api?as_username=10086 HTTP/1.1
Host: octop.example.com
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
Content-Type: application/json

{
  "url": "https://partner.example.com/mcp",
  "token": "required-bearer-token"
}
```

未传 `display_name` 时，界面展示名通常回退为 `server_name`（`partner-api`）。

### 4.5 成功响应 `200 OK`

用户名下原本已有其它 MCP 时，`servers` 会一并返回（本次不会删除它们）：

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "servers": {
    "legacy-bot": {
      "transport": "streamable_http",
      "url": "https://old.example.com/mcp",
      "display_name": "legacy-bot",
      "enabled": true,
      "headers": {
        "Authorization": "Bearer ***"
      }
    },
    "knowledge-base": {
      "transport": "streamable_http",
      "url": "https://mcp.vendor.com/mcp/sess_abc123",
      "display_name": "企业知识库",
      "enabled": true,
      "headers": {
        "Authorization": "Bearer ***"
      }
    }
  }
}
```

### 4.6 失败响应示例

用户不存在：

```http
HTTP/1.1 404 Not Found
Content-Type: application/json

{
  "error": {
    "code": "NOT_FOUND",
    "message": "user '99999' not found"
  }
}
```

非管理员代他人写入：

```http
HTTP/1.1 403 Forbidden
Content-Type: application/json

{
  "error": {
    "code": "FORBIDDEN",
    "message": "as_username requires admin"
  }
}
```

参数冲突（同时传 `as_user` 与 `as_username`）：

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{
  "error": {
    "code": "SLASH_BAD_ARGS",
    "message": "provide as_user or as_username, not both"
  }
}
```

缺少认证信息：

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{
  "error": {
    "code": "CONNECTOR_INVALID_CREDENTIALS",
    "message": "provide token or headers"
  }
}
```

### 4.7 查询已保存的自定义 MCP（可选）

```http
GET /api/connectors/custom-mcp HTTP/1.1
Host: octop.example.com
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
```

响应示例：

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "servers": {
    "knowledge-base": {
      "transport": "streamable_http",
      "url": "https://mcp.vendor.com/mcp/sess_abc123",
      "display_name": "企业知识库",
      "enabled": true,
      "headers": {
        "Authorization": "Bearer ***"
      }
    }
  }
}
```

代开通验收时，请用 **目标员工** 身份调用；管理员自己的列表中不应出现 `as_username` 代开的条目。

---

## 5. curl 示例

### 5.1 登记

```bash
curl -sS -X PUT \
  "https://octop.example.com/api/connectors/custom-mcp/servers/knowledge-base?as_username=10086" \
  -H "Authorization: Bearer ${ADMIN_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://mcp.vendor.com/mcp/sess_abc123",
    "token": "mcp-access-token-from-vendor",
    "display_name": "企业知识库"
  }'
```

### 5.2 轮换 token（同名再次 PUT）

```bash
curl -sS -X PUT \
  "https://octop.example.com/api/connectors/custom-mcp/servers/knowledge-base?as_username=10086" \
  -H "Authorization: Bearer ${ADMIN_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://mcp.vendor.com/mcp/sess_abc123",
    "token": "new-rotated-token",
    "display_name": "企业知识库"
  }'
```

---

## 6. 对接流程建议

1. 使用部署方提供的管理员账号获取 JWT（§2）。
2. 确保目标用户在 Octop 中已存在（`POST /api/users`，`username` 建议与贵司工号一致）。
3. 在贵司系统中完成远端 MCP 侧配置（URL、访问 token 等）。
4. 调用本接口 `PUT …/servers/{server_name}?as_username=…` 写入 Octop。
5. 需要更新 URL/token 时，对 **相同** `server_name` 重复 PUT，无需先删后增。

---

## 7. 与其它接口的边界

| 接口 | 区别 |
|------|------|
| `PUT /api/connectors/custom-mcp` | 替换该用户 **整份** 自定义 MCP 映射；仅适合控制台场景，**开通链路不要用**。 |
| `PATCH /api/connectors/custom-mcp/servers/{name}` | 仅修改 `enabled` / `default_open` / `shared` 等开关，不能改 url/token。 |
| `POST /api/connector-instances` | 目录型连接器（OAuth 等），不是自定义 Streamable HTTP MCP bag。 |

---

## 8. Postman

导入集合文件：**[`custom-mcp-upsert.postman_collection.json`](./custom-mcp-upsert.postman_collection.json)**。

在集合 Variables 中设置 `baseUrl`（默认 `http://127.0.0.1:8093`）、`adminUsername`、`adminPassword`、`targetUsername`、`serverName`、`mcpUrl`、`mcpToken`，先跑 **Auth → Login**，再跑 **Custom MCP → Upsert server**。

## 9. 版本与交互式文档

行为以当前部署的 Octop 版本为准。若实例开启 OpenAPI，可在 `{base}/api/docs` 查看同名路由摘要（标签 **connectors**）。

企业内部 WeKnora 开通示例见仓库 `enterprise/octop-ui/MCP-PROVISION.md`；**本文档与具体厂商无关**，适用于任意符合 Streamable HTTP + Bearer 的 MCP 服务端。