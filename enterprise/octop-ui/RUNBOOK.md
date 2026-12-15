# WeKnora 知识库入口 · 路径 B 发布与回退说明

本文中的绝对路径、unit 名、venv 位置和 Vite base **均为示例**，生产值未确认。试点前只读核对该中心的实际 unit、作用域（`systemctl` 或 `systemctl --user`）、Dashboard 静态目录、员工入口 Origin，再替换下列占位符。

`BindReadOnlyPaths=`、用户级 unit、以及现有加固选项必须在试点上验证后再推广。

禁止把 `OCTOP_HOME/env` 交给本工具；该文件由 Octop 管理，可能含其他服务凭据。只维护实例 `ui.env`。

日常改址、停用只改 JSON，不重建前端、不重启 Octop。首次挂载、更换挂载源、撤回挂载才需要 `daemon-reload` 并重启目标 unit。

发布工具把 `enterprise-ui/config.json` 写成 **0644**（世界可读、无执行位），以便 Octop 服务用户能从绑定目录提供该文件。不要把该 JSON 收成仅发布者可读（`mkstemp` 默认 0600 会导致员工入口 403，入口失败即关闭）。

---

## 0. 试点前核对（只记录路径与服务标识）

1. 实际 unit 名与作用域。
2. 进程读取的 Dashboard 静态目录（Python 包内 `octop/dashboard` 的真实路径）。
3. 员工浏览器 Origin 与路径前缀（Vite base 未确认，构建不要写死）。
4. 是否与其他中心共用 venv；共用时不得把各中心 JSON 写进同一份包内文件。
5. 登录入口如何把请求分到本中心。

示例（须替换）：

| 项 | 示例 |
|---|---|
| 实例标识 | `sales` |
| ui.env | `/etc/smc/octop-ui/sales/ui.env` |
| 企业静态目录 | `/srv/smc/octop-ui/instances/sales/releases/ui-r1/dashboard/` |
| drop-in | `/etc/systemd/system/octop.service.d/20-enterprise-dashboard.conf` |
| 绑定目标 | `/actual/path/to/python-package/octop/dashboard` |
| 员工配置 URL | `https://octop.example.com/enterprise-ui/config.json` |

---

## 1. 首次启用

1. 用与该中心 Octop 版本匹配的提交构建企业 Dashboard（沿用现场已验证的 Vite base，不要在本仓库写死未确认前缀）。
2. 把构建产物放到该实例的企业静态目录（示例：`…/releases/ui-r1/dashboard/`）。
3. 先发布空配置：

   ```bash
   # 示例：清空或省略 OCTOP_WEKNORA_EMBED_URL 后应用
   python3 enterprise/octop-ui/publish_config.py \
     --instance sales \
     --env /etc/smc/octop-ui/sales/ui.env \
     --dashboard-dir /srv/smc/octop-ui/instances/sales/releases/ui-r1/dashboard \
     --verify-url https://octop.example.com/enterprise-ui/config.json
   ```

4. 安装 drop-in（文件名不要用 `10-nofile.conf` 或 `15-resource-limits.conf`），源和目标换成现场绝对路径。模板：`templates/20-enterprise-dashboard.conf`。
5. 按对应 manager 执行 `daemon-reload`，重启**该**实例 unit。首次挂载需要重启。
6. 先验证原登录、对话、其他菜单、一个 WebSocket、一次下载、一个插件资源。知识库入口此时应对管理员也隐藏。
7. 在 `ui.env` 填入员工可打开的 WeKnora 绝对地址，再次运行发布工具（只写 JSON）。普通刷新后有权限者应看到「知识库」并打开 iframe。
8. 用管理员、仅持 `knowledge_bases` 或 `knowledge_settings` 之一者、均无权限者核对菜单 / 自定义导航 / 书签。无权限者不得发出 iframe 请求。
9. 用一条历史原生引用 `/knowledge-bases?kb=…&doc=…` 验证：只打开配置页，**不**把原生 ID 传给 WeKnora，并告知业务方旧定位失效。

发布失败时以员工入口刷新后的实际行为为准。工具在无法核实时把 `verify.status` 标为 `unknown`，不可把失败的撤销报成已关闭。

**知识库权限（与 publish 无关，易忘）**：完整说明见 **[DEPLOYMENT.md §5](./DEPLOYMENT.md#5-知识库权限上线易忘)**。摘要：**角色模板**只影响**以后新建**（及换角色时拷贝）的用户；**历史存量**须在实例库 **`users.permissions`** 批量追加 `knowledge_bases`（必要时 `knowledge_settings`），**直接改库后重启 Octop**，员工刷新。勿以为只改角色管理或只 publish 就能给几百老用户开菜单。

---

## 2. 日常改址（只改 JSON）

1. 编辑该中心 `ui.env` 中的 `OCTOP_WEKNORA_EMBED_URL`。
2. 对**当前已绑定、正在提供服务的目录**再跑发布工具（原子替换 `enterprise-ui/config.json`）。
3. 不要重建 Dashboard，不要重启 Octop。
4. 员工普通刷新后打开新地址。已打开的 iframe 在刷新或离开页面前可能仍显示旧页。
5. 核对其他中心未跟随变化。

仅编辑 env、不运行发布工具，不承诺热更新。

---

## 3. 停用 WeKnora（企业 Dashboard 继续服务）

1. 清空或删除该中心 `OCTOP_WEKNORA_EMBED_URL`。
2. 再跑发布工具，得到 `{"weknoraEmbedUrl":null}`。
3. 不要重启 Octop。刷新后菜单隐藏；书签直达 `/knowledge-bases` 为原「页面不存在」，无 iframe 请求。
4. 个人导航偏好仍保留；重新启用后按原排序/隐藏恢复，自定义导航不能在停用期间把入口加回来。

若需要立即阻止用户打开旧 WeKnora 地址，应在 WeKnora 侧收权；本工具只关闭 Octop 入口。

---

## 4. 恢复 Octop 原生前端

1. **只撤回本次新增的** `20-enterprise-dashboard.conf`（或现场实际文件名），不要动 `10-nofile.conf`、`15-resource-limits.conf` 或其他已有 drop-in。
2. 按对应 manager `daemon-reload` 并重启该实例。撤回挂载需要重启。
3. 从员工入口用新标签页打开：应看到原生知识库；历史 `?kb=&doc=` 按上游版本恢复。
4. 已安装的 PWA / 旧标签页可能仍拿着企业壳，按现场缓存与 Service Worker 流程验证不会白屏。
5. 实例数据、其他中心、原 unit 的 ExecStart / 用户 / 端口 / `OCTOP_HOME` 应保持不变。

回退企业前端版本（仍用企业 UI）时：切到与当前后端匹配的上一前端发布目录，必要时重启以重新绑定，并**重新生成当前中心配置**，不要复活历史地址。

---

## 5. 试点必须验证的事项

- `BindReadOnlyPaths=` 在该 unit 的 mount namespace 中是否生效；服务用户对源目录是否可读。
- 用户级 unit（`systemctl --user`）在该主机是否支持同样的绑定。
- 现有加固选项是否导致绑定失败或读不到 JSON。
- HTTPS 的 Octop 嵌入 HTTP WeKnora 会被混合内容拦住；试点应填可用 HTTPS 页。
- Octop 的 `frame-src`、WeKnora / Casdoor 的 `frame-ancestors` 与 Cookie SameSite。嵌入失败时外层仍保留「重新加载」「新标签页打开」。
- 跨源 iframe 的 `load` 不代表业务成功；父页不读内部 DOM、Cookie 或登录态，也不注入 JWT。

WeKnora 业务登录（Casdoor SSO，不写进 Octop 进程）：实例 `ui.env` 中 `OCTOP_WEKNORA_EMBED_URL` 填 WeKnora 的 `…/api/v1/auth/oidc/start`（正式须 HTTPS）；Casdoor 上 WeKnora 应用开启自动登录；Octop OIDC 与 WeKnora OIDC 须同一 Casdoor。详见交付包 `docs/部署报告-WeKnora嵌入.md` §3.1。Octop 登录页在管理端启用 OIDC 后自动进 Casdoor；本地表单用 `/login?local=1`。

路径 B 不可用时，改到可按实例提供静态资源的入口（PRD 路径 A），不要往共享包目录复制各中心 JSON。
