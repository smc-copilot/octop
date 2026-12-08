# 企业定制登记（路径 B · WeKnora）

合入上游 Octop 新版本前，用本文件对照本分支相对上游的**源码改动**与**现场配置**。发布与回退步骤见 [RUNBOOK.md](./RUNBOOK.md)；功能说明见 [README.md](./README.md) 的「前端适配清单」。

交付包中的试点记录与 Casdoor/WeKnora 登录验收见：`octop-weknora-casdoor-entry-deployment/docs/部署报告-WeKnora嵌入.md` §3.1（不在本仓库内）。

## 源码改动（须合并/回归）

| 路径 | 定制内容 | 升级时注意 |
|---|---|---|
| `dashboard/src/enterpriseUi/` | 读 `enterprise-ui/config.json`，控制知识库入口 | 与上游路由、AuthGuard 冲突时优先保留本分支 iframe 行为 |
| `dashboard/src/pages/WeKnoraEmbed/` | `/knowledge-bases` iframe 与工具条 | 同上 |
| `dashboard/src/routes/index.tsx`、`sidebarNav.tsx`、`Sidebar.tsx` | 知识库菜单与全屏路由 | 导航合并时检查 `knowledgeBasesEnabled` |
| `dashboard/src/pages/KnowledgeBases/` | 原生页保留、路由不挂载 | 勿误删；回退企业壳时上游路由可能恢复 |
| `dashboard/src/pages/Login/index.tsx` | `VITE_OCTOP_OIDC_AUTO_LOGIN=true` 时 `/login` 自动发起 OIDC（Casdoor） | 合并登录页时保留 env 门控与 `?local=1` 跳过；勿加 `prompt=login` |
| `dashboard/src/vite-env.d.ts` | 声明 `VITE_OCTOP_OIDC_AUTO_LOGIN` | 类型合并 |
| `enterprise/octop-ui/publish_config.py` 及本目录模板 | 实例 `ui.env` → `config.json` 发布 | 工具脚本按企业目录整体保留 |

历史企业个性化（同分支其他提交，合并时一并核对）：如 `AvatarDropdown`、文案等，见 `git log --oneline --grep=企业个性化` 或本分支相对 `develop` 的 diff。

## 现场配置（不进 git 默认值）

| 项 | 位置 | 说明 |
|---|---|---|
| WeKnora 嵌入地址 | `/etc/smc/octop-ui/<实例>/ui.env` → `OCTOP_WEKNORA_EMBED_URL` | 试点用 `…/api/v1/auth/oidc/start`（正式 HTTPS）；`publish_config.py` 写入 Dashboard 静态目录 |
| Casdoor | WeKnora 应用开启自动登录；与 Octop 同一 IdP | 不写进 Octop 仓库 |
| Octop 登录自动跳 OIDC | 企业构建设 `VITE_OCTOP_OIDC_AUTO_LOGIN=true`；本地 `dashboard/.env.local` | `.gitignore` 已忽略 `.env.*` |
| `dashboard/public/enterprise-ui/config.json` | 仓库内保持 `{"weknoraEmbedUrl":null}` | 仅发布产物；**勿提交**实例 URL |

## 升级后最小验收

1. `ui.env` 发布 + 员工入口 `GET …/enterprise-ui/config.json` 与现场一致。
2. Octop Casdoor 登录 → 知识库 iframe 内 WeKnora 已登录（非 WeKnora `/login` 表单）。
3. 若启用 `VITE_OCTOP_OIDC_AUTO_LOGIN`：未登录访问 `/login` 自动进 Casdoor；`/login?local=1` 仍显示本地表单。