# 局域网个人学习站实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 保留现有阅读体验，交付可登录、可维护内容、可备份恢复的局域网个人学习网站。

**Architecture:** 保留仓库根目录 React 前端，新增 backend/ FastAPI 模块化单体。SQLite 与媒体使用宿主机本地持久卷，web 容器同源反代 api，Docker Compose 统一部署。

**Tech Stack:** React 18 / TypeScript / Ant Design / Less Modules；Python 3.12 起 / FastAPI / Pydantic v2 / SQLAlchemy 2 / Alembic / SQLite / Uvicorn；Nginx / Docker Compose；pytest / Ruff / Vitest / Playwright / ESLint / Prettier。

---

- 日期：2026-09-26；依据：[PRD v2](PRD.md)。T01 已完成且用户已确认；T02 已完成且用户已确认；T03 已完成且用户已确认；T04 已完成且用户已确认；T05 已完成且用户已确认；T06 已完成且用户已确认；T07 已完成且用户已确认；T08 已完成且用户已确认；T09 已完成且用户已确认；T10 已完成且用户已确认；T11 已完成本机、Ubuntu 目标机与第二台局域网设备验收且用户已确认；T12 发布前完整验收已完成，当前进度 12/12，等待用户审阅交付结果。每个任务完成后都停下，收到确认后才开始下一项。
- 原静态版计划归档于 [archive/implementation-plan-static-v1.md](archive/implementation-plan-static-v1.md)。
- 规划阶段只更新文档；现已按用户要求开始实施。T01 开始时工作区干净，基线提交为 `4c35250`；不修改已有 TODO 清单，不自动提交 Git。
- 用户已授权按本计划逐项实施，仍保留默认 SQLite、本地存储、HTTP 局域网、无草稿发布、CLI 备份恢复及单账号全站登录的决策。
- 各阶段以可演示、可测试的交付为边界。任务内步骤建议 15–60 分钟，复杂页面拆分小提交；估时是单人开发工作量参考，不是自动执行时长承诺。

## 1. 已核实的代码基线

| 位置                                               | 当前状态                                         | 改造方式                                                                       |
| -------------------------------------------------- | ------------------------------------------------ | ------------------------------------------------------------------------------ |
| `src/features/library/services/content.service.ts` | 永久缓存 indexPromise；读取静态 JSON 与 Markdown | 原接口逐步适配 API，成功写入后失效缓存，失败不永久缓存                         |
| `src/features/library/types.ts`                    | 原始多语言类型与展示类型已分开                   | 保留展示模型；增加 API DTO 和版本信息，管理接口保留原始翻译                    |
| `src/features/library/hooks/use-anime-list.ts`     | 拉全量场景计算数量                               | 改用动漫接口返回的 sceneCount，保留 Hook 对页面的输出结构                      |
| `src/features/library/hooks/use-scene.ts`          | 分别加载场景、正文与导航                         | 一个详情请求获得完整数据，兼容当前组件消费方式                                 |
| `src/pages/anime-page/anime-page.tsx`              | 页面内加载及标题/标签筛选                        | 用领域 Hook 承接请求，保持布局与筛选范围                                       |
| `src/pages/search-page/search-page.tsx`            | 只搜索标题/标签                                  | 接后端全文子串搜索，保留 UI 和 URL q 参数                                      |
| `src/router/index.tsx`                             | HashRouter，四个阅读路由                         | 添加认证守卫和管理路由，不更改现有 URL                                         |
| `src/utils/resolve-image-url.ts`                   | 相对路径拼接 VITE_IMAGE_BASE_URL                 | 根路径 `/media/` 优先原样返回；导入时解析旧图片基地址                          |
| `public/data/`                                     | 1 部动漫、2 个场景及各语言 Markdown              | 先备份/导入，最终移出公开静态资源目录                                          |
| `package.json`                                     | 只有 dev/build/preview/deploy                    | 首先补 typecheck/lint/format:check/test/test:e2e，不把 vite build 等同类型检查 |

关键限制：不在接后端时重做阅读 UI；不默认增加 Redis、Celery、PostgreSQL；不把生产 API 故障回退到静态笔记，否则会掩盖故障并绕过权限。

## 2. 文件与职责规划

以下是目标路径，不代表已经创建。Python 使用可直接 import 的单词模块名，保留 `__init__.py`；前端新增文件使用 kebab-case。既有文件无需仅为统一命名进行无关重命名。

```text
backend/
  pyproject.toml                  # 依赖、pytest、Ruff 配置
  uv.lock                         # 实施时生成，uv 管理 .venv
  alembic.ini
  migrations/env.py
  migrations/versions/initial.py  # 账号/会话初始表
  migrations/versions/catalog.py  # 内容表增量迁移
  migrations/versions/media.py    # 素材/引用增量迁移
  migrations/versions/importing.py # 导入记录增量迁移
  app/__init__.py
  app/main.py                     # 应用工厂、路由装配、生命周期
  app/cli.py                      # init-account/reset-password/import/backup/restore 等入口
  app/core/config.py              # 配置校验
  app/core/database.py            # engine、Session、事务与 SQLite pragmas
  app/core/errors.py              # 错误码与请求 ID
  app/core/storage.py             # 数据目录布局与受控 current 指针
  app/core/security.py            # 哈希、token、来源和 CSRF 公共工具
  app/auth/{router,schemas,models,service,repository,dependencies}.py
  app/catalog/{router,schemas,models,service,repository,localization}.py
  app/media/{router,schemas,models,service,repository,storage,references}.py
  app/maintenance/{router,schemas,service,importer,backup,restore,models}.py
  tests/conftest.py
  tests/{health,auth,catalog,search,media,importing,backup,contract}.py
src/
  services/http-client.ts          # 请求/响应拦截器、Cookie、CSRF、错误映射
  features/auth/{types.ts,index.ts,auth-provider.tsx}
  features/auth/services/auth-service.ts
  features/auth/hooks/use-auth.ts
  features/library/hooks/{use-anime.ts,use-search.ts}
  features/admin/services/{anime-service,scene-service,media-service,system-service}.ts
  features/admin/hooks/{use-anime-editor,use-scene-editor,use-media-library}.ts
  features/admin/components/{localized-fields,markdown-editor,media-picker}/
  features/admin/types.ts
  layouts/{admin-layout.tsx,admin-layout.module.less}
  pages/login-page/
  pages/admin-anime-list-page/
  pages/admin-anime-edit-page/
  pages/admin-scene-list-page/
  pages/admin-scene-edit-page/
  pages/admin-media-page/
  pages/admin-system-page/
  router/require-auth.tsx
  tests/{content-service,locale,auth,admin}.test.tsx
  tests/setup.ts
  types/api-contract.ts            # OpenAPI 生成；生成命令固定版本
e2e/
  {reading,admin,auth,recovery}.spec.ts
  fixtures/
content-legacy/                    # 从 public/data 移入的迁移源，不公开发布
ops/
  web.dockerfile
  api.dockerfile
  nginx.conf
scripts/
  verify-private-build.mjs         # 断言 dist 不含旧笔记
compose.yaml
compose.dev.yaml
.dockerignore
.env.example
eslint.config.js
prettier.config.js
postcss.config.js                  # Autoprefixer
vitest.config.ts
playwright.config.ts
docs/
  api-contract.md
  deployment.md
  backup-restore.md
  verification-report.md
```

`{a,b}.py` 表示具体分别创建 a.py 和 b.py。仅在任务用到时创建文件，不预生成空模块。页面目录各包含同名 `.tsx`、`.module.less`、`index.ts`；专用组件与 Hook 就近组织，遵循 @react-file-structure；后续管理 UI 开发使用 @frontend-design，但必须延续现有设计。

## 3. 里程碑、依赖和预估

| 阶段                | 对应任务 | 可验收结果                       | 参考工作量 |
| ------------------- | -------- | -------------------------------- | ---------- |
| M0 基线与契约       | T01–T02  | 原 UI 基准、质量命令、后端可启动 | 1–2 天     |
| M1 安全与内容内核   | T03–T05  | 登录、数据库 CRUD、鉴权媒体可用  | 2–3 天     |
| M2 迁移与原前端接入 | T06–T07  | 原内容迁移，原阅读页面完整可用   | 2–3 天     |
| M3 内容管理         | T08–T09  | 浏览器完整编辑闭环               | 2–3 天     |
| M4 运维闭环         | T10–T11  | Docker、备份、恢复、密码重置     | 1.5–2.5 天 |
| M5 回归交付         | T12      | 跨设备验收及恢复证据             | 1–2 天     |

总计参考约 10–16 个工作日；实际以数据质量、目标 NAS 兼容性和验证结果调整。依赖主线：T01 → T02 → T03 → T04 → T05 → T06 → T07 → T08/T09 → T10 → T11 → T12。不要在认证和媒体引用规则确定前独立搭出一套临时管理 API。

## 4. 分步执行任务

### T01：建立原前端基线和质量工具

**文件：** 修改 `package.json`、`pnpm-lock.yaml`、`.gitignore`；新增根目录 ESLint/Prettier/PostCSS/Vitest/Playwright 配置、`src/tests/setup.ts`、`src/tests/locale.test.tsx`、`e2e/reading.spec.ts`、`docs/verification-report.md`。

- [x] 记录当前 Git 状态和用户已有修改，安装锁定依赖，运行原 `pnpm build`、`pnpm exec tsc --noEmit`，记录原有失败，不混入功能修改。
- [x] 添加 scripts：`typecheck`、`lint`、`format:check`、`test`、`test:e2e`，并配置测试匹配规则；Python 测试文件用单词名，后续 pyproject 设置 `python_files = ["*.py"]` 且 testpaths 仅 tests。
- [x] 增加前端语言回退测试（通用值、缺失当前语言、空标签数组、正文优先级）；拍摄首页/动漫/场景/搜索在 1440px 和 390px 的基准截图，覆盖四语言/双主题组合。
- [x] 配置 Autoprefixer 和现代浏览器范围；检查既有样式与构建产物没有非预期变化。不调整阅读组件视觉。
- [x] `pnpm lint && pnpm format:check && pnpm typecheck && pnpm test --run && pnpm build`；预期全通过。存量格式问题单独最小修复并说明。

**状态：** 已完成，用户已确认进入 T02。证据见 [验证报告](verification-report.md)。

**验收：** 基准截图、可重复质量命令、当前行为清单齐全。建议提交边界 `chore: establish verification baseline`，提交前检查暂存区，不带入用户修改。

### T02：FastAPI 骨架、配置和数据库迁移

**状态：** 已完成，用户已确认进入 T03；仅实现基础骨架，未提前创建账号或内容表。证据见 [验证报告](verification-report.md)。

**文件：** 新增 `backend/pyproject.toml`、`backend/uv.lock`、`backend/app/main.py`、`backend/app/core/{config,database,errors,storage}.py`、`backend/alembic.ini`、`backend/migrations/env.py`、`backend/tests/{conftest,health}.py`；新增 `docs/api-contract.md`、`.env.example`。

- [x] 建立 uv 项目和局部虚拟环境，锁定兼容版本；测试依赖只进开发组，不使用全局 pip 安装。
- [x] 先编写 live/ready 测试：进程存活返回 200；数据库结构未迁移、目录不可写时 ready 返回 503，响应不泄漏真实路径。
- [x] 实现应用工厂、配置验证、统一异常响应和请求 ID；SQLAlchemy 同步 Session 按请求关闭，SQLite 开启 foreign_keys、WAL、busy_timeout=5000，单 worker。
- [x] 初始化 Alembic 环境，给所有后续模型同一 metadata；迁移首次运行时调用 storage 初始化空卷的 `/data/generations/<id>` 与受控相对链接 `/data/current`，数据库和媒体统一使用 current/app.db、current/media，非空异常布局拒绝自动覆盖；ready 检查 Alembic head，不以“连得上数据库”代替迁移完成。
- [x] 在 `docs/api-contract.md` 固化 PRD 第 6 节的请求/响应例子、分页、排序、版本冲突、错误码、camelCase/alias、枚举和限制，后续 OpenAPI 必须一致。
- [x] 在 backend 目录运行 `uv sync --frozen`、`uv run pytest tests/health.py -v`、`uv run ruff check .`；预期通过，能用 `uv run uvicorn app.main:app --host 127.0.0.1 --port 8000` 启动。

**验收：** 无内容数据库也可诊断启动，配置错误明确报错；不要求尚未建表的 ready 提前通过。

### T03：账号、会话与初始化 CLI

**状态：** 已完成，用户已确认进入 T04；本轮实现后端账号、会话与 CLI，前端登录在 T07 接入。证据见 [验证报告](verification-report.md)。

**文件：** 新增 `backend/app/auth/{router,schemas,models,service,repository,dependencies}.py`、`backend/app/core/security.py`、`backend/app/cli.py`、`backend/tests/auth.py`；新增 `backend/migrations/versions/initial.py`（账号与会话）。

- [x] 写失败测试：初始化只允许一个账号、无默认密码、登录错误、登录限速、来源校验、Cookie 标志、CSRF、过期、退出、修改和重置密码撤销全部会话。
- [x] 使用密码哈希库（实施时验证 Argon2id 支持）及高熵随机 token；只持久化 token 哈希。固定会话 7 天，不设计 JWT 刷新系统。
- [x] 实现 init-account/reset-password CLI 交互式密码输入；提供适合容器 secret 文件的非交互输入选项，避免密码放命令行参数和日志。
- [x] 实现 PRD auth API；GET session 返回 CSRF token。无会话所有内容路由一律 401，错误响应统一。
- [x] 登录按来源 IP + 用户名限速，单 worker 内存计数即可，说明重启清空计数；生产代理只信任内部 Nginx 地址，不接受任意伪造转发头。
- [x] 在 backend 目录运行 `uv run alembic upgrade head`、`uv run pytest tests/auth.py -v`；验证第二次初始化不会覆盖账号。

**验收：** 直接 API 调用也受保护；密码无明文落盘；登录、注销、重置均可演示。

### T04：动漫、场景、语言和搜索服务

**状态：** 已完成，用户已确认进入 T05；本轮以 HTTP(S) 图片外链验证内容闭环，本地素材上传与引用表在 T05 接入。证据见 [验证报告](verification-report.md)。

**文件：** 新增 `backend/app/catalog/{router,schemas,models,service,repository,localization}.py`、`backend/tests/{catalog,search,contract}.py`；新增 `backend/migrations/versions/catalog.py` 并串联 initial revision，之后每次结构变更新增 revision，不修改已执行的 migration。

- [x] 写关联约束与原子性测试：重复 ID、孤儿场景、带场景动漫不能删、场景换动漫、更新/删除版本冲突、写入失败回滚。
- [x] 写语言及排序用例：通用字段、四语言回退、空字符串/null 差别、空数组、相同 order、未设置 order、单场景上下篇；确定 ID ASCII 比较规则，并记录与当前 localeCompare 的边界差异。
- [x] 实现阅读/管理两套 schema 与路由，共享 service；管理返回原始翻译，阅读返回回退后的展示数据；前端只通过 API 接口依赖后端。
- [x] 实现完整保存、If-Match 删除、version 条件更新、UTC 时间、动漫计数；管理分页总数与筛选结果一致。元数据列表不带正文。
- [x] 先写正文/动漫标题命中、中文/日文、大小写、百分号、空查询与 locale 回退测试，再实现后端统一子串搜索。
- [x] 先 `uv run alembic upgrade head`，再 `uv run pytest tests/catalog.py tests/search.py tests/contract.py -v`；验证所有读取/修改接口未登录均 401。

**验收：** API 可维护和阅读内容；测试包含两个客户端同时保存时只有一个成功。

### T05：受保护的图片上传和引用完整性

**状态：** 已完成，用户已确认进入 T06；实现本地素材上传、读取与内容引用事务。证据见 [验证报告](verification-report.md)。

**文件：** 新增 `backend/app/media/{router,schemas,models,service,repository,storage,references}.py`、`backend/tests/media.py`；修改 catalog service，新增 `backend/migrations/versions/media.py`，串联 catalog revision。

- [x] 写真实小图片 fixture 与拒绝用例：超限、伪扩展名、SVG、超像素、解码失败、路径穿越、未登录取图。
- [x] 实现 10 MiB 流式限制、解码校验、随机 storageKey、临时文件同目录硬链接原子发布并移除临时名称；校验失败/数据库失败清理暂存文件，上传成功返回素材 ID 与规范 URL。
- [x] 实现 `/media/{id}` 鉴权读取和私有缓存；不使用暴露整个媒体目录的 StaticFiles 挂载。
- [x] 保存 catalog 时同事务更新 MediaReference（含封面、截图、缩略图及 Markdown AST 解析的内部图片）；引用更新与素材删除竞争用写事务协调，必要时 SQLite BEGIN IMMEDIATE。
- [x] 实现素材分页/unused 筛选和删除 409；删除采用先标记不可引用、再删除文件与元数据的可恢复步骤，失败保留可诊断状态，不能出现仍被引用的文件被删。
- [x] 先 `uv run alembic upgrade head`，再 `uv run pytest tests/media.py tests/catalog.py -v`；加入上传后取消表单、替换图片、引用中图片删除和并发引用竞争测试。

**验收：** API 上传图片可被已登录阅读端显示；损坏输入和引用破坏被阻止。

### T06：旧内容导入与公开文件隔离

**状态：** 已完成，用户已确认进入 T07；真实数据导入和静态隔离验证通过。此阶段阅读前端暂不可用，不发布。

**文件：** 新增 `backend/app/maintenance/{importer,models}.py`、`backend/tests/importer.py`、`backend/migrations/versions/importing.py`、`scripts/verify-private-build.mjs`；修改 cli；将 `public/data/` 移到 `content-legacy/`（在导入验证通过后执行）。

- [x] 原始数据只读备份，制作含缺 Markdown、嵌入正文优先级（含当前语言空字符串时转读 Markdown）、混合语言、相对图片路径、重复 ID 与孤儿场景的测试 fixture。
- [x] 实现 `uv run python -m app.cli import-content --source ../content-legacy --dry-run`，输出数量、校验和、外链清单和逐条错误；source 根内路径按现有 `data/` 前缀归一，不允许逃逸。
- [x] 先执行增量迁移 `uv run alembic upgrade head`，再实现正式导入：同批事务、空库约束、摘要重复导入 no-op；有更新内容时拒绝覆盖。保存有效四语言正文、原始字段与导入清单用于比对。
- [x] 对当前 1 部动漫/2 场景导入测试数据库；逐字段及四语言正文比对，保留 stable ID 与上下篇；`uv run pytest tests/importer.py -v` 全通过。
- [x] 将迁移源移到 content-legacy，更新导入命令路径；禁止 web 的构建上下文带入它，构建后 assert dist 不含 `data/index.json`、场景 Markdown 或迁移源内容。
- [x] 切换生产 API 之前保留原前端 Git 基线以便回退；不要实现登录失败后读取迁移源的运行时降级。

**验收：** 导入不丢字段、不重复、不覆盖编辑；静态构建无法下载私人笔记。T06 移除公开数据到 T07 接完 API 之间为短暂开发中间态，不对用户发布。

### T07：登录前端与原阅读界面接入 API

**状态：** 已完成，用户已确认进入 T08；登录和真实 API 阅读已恢复。

**文件：** 新增 `src/services/http-client.ts`、auth 功能目录、login-page、`src/features/auth/require-auth.tsx`、`src/features/library/hooks/{use-anime,use-search}.ts`、`src/types/api-contract.ts`；修改 content.service.ts、原有 Hooks、types.ts、router、app-header、anime/search 页面数据逻辑、resolve-image-url.ts、vite.config.ts、四语言 common.json；新增前端 API/auth 测试。

- [x] 增加统一 HTTP 客户端（可用 Axios），集中设置 credentials、CSRF 和 401/字段错误映射；只对幂等 GET 提供重试，写请求不自动重放。
- [x] 从后端 OpenAPI 生成 TS 契约并锁定生成工具版本；组件 Props 与手写 DTO 使用 interface，生成类型不手工修改；加契约漂移检查脚本。
- [x] 先按 T01 记录兼容读取旧 `i18nextLng` 并迁移到 `app.locale`，验证 UI 切语言/刷新保持，避免偏好丢失；新建登录页、AuthProvider 和 RequireAuth；合法站内 returnTo 校验；退出清理内存数据与缓存、跳转登录。认证失效时保留当前表单进程内数据，用重新登录弹窗恢复，完整刷新不承诺保留。
- [x] contentService 改为 API 适配，去掉永久 indexPromise；通过 hooks/use-anime-list 保持 sceneCountByAnimeId 输出，use-scene 使用单个详情响应。
- [x] 将动漫/搜索请求移到领域 Hooks；搜索使用 URL q，AbortController 或请求序号避免快速搜索/切语言时旧响应覆盖新状态。
- [x] 统一失效策略：默认不做长期跨页面缓存；写成功后重新拉取关联内容，focus/返回阅读页重新读取，取消过期请求；本地 `/media/` 不拼接旧 base URL。
- [x] 配置开发代理 `/api`、`/media`、`/health` 到本机后端，开发不开放任意 CORS。新增管理入口并暂时指向下阶段页面。
- [x] `pnpm test --run && pnpm typecheck && pnpm build`；跑原四页面截图与语言/主题回归，允许的差异仅为登录/管理/退出入口和更完整搜索结果。

**验收：** 登录后原界面读取真实数据库；保存 API 后刷新可见变化；未经登录的直链和媒体被保护。

### T08：管理布局和动漫 CRUD

**状态：** 已完成，用户已确认进入 T09；管理布局、动漫 CRUD、原值保真和草稿保护已通过真实浏览器验收，证据见 [验证报告](verification-report.md)。

**文件：** 新增 admin-layout、admin-anime-list-page、admin-anime-edit-page、`src/features/admin/services/anime-service.ts`、`src/features/admin/hooks/use-anime-editor.ts`、`src/features/admin/components/localized-fields/`、admin types；修改 router 与四语言词条；测试 `src/tests/admin.test.tsx`、`e2e/admin.spec.ts`。

- [ ] 搭建管理侧导航（动漫、场景、素材、系统）与返回阅读入口，路由按需加载，复用主题。
- [ ] 完成动漫分页列表、标题过滤、空状态和错误重试；表单支持语言 tab、缺失提示、封面选择接口及稳定 ID。
- [ ] 表单只提交用户真实填写值，不提交语言回退后的展示值；提交状态、422 字段错误、409 冲突和未保存离开提醒齐全。
- [ ] 完成版本化删除确认，关联场景时说明阻止原因；新建成功可直接进入“添加场景”。
- [ ] 写浏览器测试：创建→编辑→阅读端查看；有关联场景不能删；两个标签页编辑触发 409。
- [ ] `pnpm lint && pnpm format:check && pnpm typecheck && pnpm test --run` 全通过，检查 390px 管理布局可操作。

**验收：** 浏览器可完整管理动漫，现有阅读页样式不变。媒体选择器可在 T09 完成后接通，T08 不宣称完整管理闭环已完成。

### T09：场景编辑、Markdown 预览与素材页

**状态：** 已完成，用户已确认进入 T10；场景编辑、Markdown 预览与素材页已通过验收，证据见 [验证报告](verification-report.md)。

**文件：** 新增 admin-scene-list/edit-page、admin-media-page；admin 下 scene/media services、对应 Hooks、markdown-editor/media-picker 组件；补充四语言词条及 `e2e/admin.spec.ts`。

- [x] 场景列表实现动漫/标题标签筛选、分页和排序值编辑入口；编辑表单覆盖 PRD 全字段，不增加发布状态。
- [x] Markdown 编辑器复用 react-markdown/remark-gfm 配置；统一预览与阅读端安全链接/图片规则，使用媒体选择器插入规范路径。
- [x] 素材页上传/分页/未引用筛选/使用位置/删除确认；封面、主图和缩略图均可选择已有素材；外链模式与媒体 ID 模式互斥。
- [x] 增加上传失败/保存失败/取消编辑/正文为空/移动场景/版本冲突/删除状态；保留未保存输入，不通过整页刷新解决 API 错误。
- [x] 浏览器端完成“建动漫 → 上传截图 → 写多语言笔记 → 保存 → 搜正文 → 阅读 → 修改 → 再阅读”链路。
- [x] 验证引用中的图片不能删除，取消编辑留下的素材可筛选删除，Markdown 内图片也受保护；所有上传校验以服务端结果为准。

**验收：** 内容维护不需要触碰代码或静态文件；四语言/双主题管理可用。

### T10：备份恢复 CLI 与系统页

**状态：** 已完成且用户已确认；Docker 实际挂载演练已在 T11 补验通过，见 [验证报告](verification-report.md)。

**文件：** 新增 `backend/app/maintenance/{router,backup}.py`、`backend/app/core/maintenance_lock.py`、`backend/tests/backup.py`；修改 CLI、API 生命周期和迁移锁；新增 admin-system-page、system-service.ts、`docs/backup-restore.md`。备份与恢复共享校验逻辑，集中于 backup.py。

- [x] 写备份包契约：manifest 格式版本/应用版本/结构版本/文件列表与 SHA-256；单独记录外链清单和不被备份的部署配置。
- [x] 实现停 API 后执行的 backup 命令：SQLite backup API 输出 current/app.db 的一致副本，复制 current/media 全部媒体到临时目录（不打包其他历史 generation），再打包并原子发布至 `/backups`；备份结果元信息供系统页显示。
- [x] restore 默认拒绝覆盖非空数据；显式替换模式先备份旧目录，再校验版本、文件完整性、目录逃逸、数据库 integrity_check 和媒体引用；在 `/data/generations/<新ID>` 写入并验证成功后，用同卷临时链接原子替换 `/data/current` 指针。禁止重命名 `/data` 挂载点；当前链接目标须为根内受控 generation，不能由压缩包创建。切换前失败保留旧指针，切换后旧 generation 保留供回退，文档提供停止 API 后恢复旧指针的方法。
- [x] 恢复后删除所有会话；权限/磁盘空间/中断错误可定位且不破坏原数据。应用版本回退必须同时恢复兼容的数据库备份，禁止假定 Alembic downgrade 总能保留数据。
- [x] 系统页展示计数/版本/占用/最近成功备份、修改密码和 CLI 使用说明；不提供浏览器危险恢复操作。
- [x] `uv run pytest tests/backup.py -v`，覆盖新卷恢复、篡改/缺文件包、路径穿越、非兼容版本、非空目标保护、被中断备份不显示成功，以及本地数据根 inode 不变、真实进程切换前硬退出仍可用旧数据。
- [x] Docker bind mount 实际演练于 T11 补验通过：根 inode 不变、切换前硬退出后旧库仍可用、全新卷恢复后会话撤销。

**验收：** 用新目录恢复后账号可登录（旧会话不可用）、记录与所有本地媒体一致。

### T11：Docker Compose 和运行手册

**状态：** 已完成本机 Docker、Ubuntu `192.168.66.204` 目标机及 Mac 第二设备验收；用户已确认进入 T12。仅使用隔离测试数据，未切换正式数据。

**文件：** 新增 compose.yaml、compose.dev.yaml、ops Dockerfiles/nginx.conf、.dockerignore；更新 .env.example、README.md、docs/deployment.md、docs/backup-restore.md；维护私有构建检查。

- [x] web 多阶段构建并运行 Nginx；api 用锁定 Python 基础镜像、非 root 用户和 uv 锁文件安装；不用开发热重载作为生产启动命令。
- [x] api 仅在 Compose 内部网络暴露 8000；web 映射 `${LAN_BIND_IP}:${WEB_PORT}:80`，默认 LAN_BIND_IP=127.0.0.1，部署到局域网时显式改为主机局域网 IP。
- [x] Nginx 转发 API、受保护媒体与健康检查，正文上传上限略高于 multipart 总体积，文件实际限制仍由 API 校验；不挂载公开媒体目录和迁移源。反代不可缓存登录响应。
- [x] `/data` 与 `/backups` 独立 bind mount，设置所有权/写权限并验证；DB 文件不放网络共享。api 健康后再启动 web，迁移失败不启动业务。
- [x] 补验 T10 的真实 bind mount 指针切换与切换前中断保护；使用下面“目标命令”完成初始化、旧数据导入、重启、备份、恢复演练，并据真实参数更新手册；迁移源通过一次性只读挂载提供，不内置镜像。
- [x] 文档明确 HTTP/HTTPS Cookie 配置、改密、磁盘满、上传失败、迁移失败、端口冲突与跨设备访问排查；依赖/镜像在联网阶段准备，本地运行无需外网。

- [x] 完成 Ubuntu 24.04.2 LTS / x86_64 主机和 Mac Chrome 第二设备现场验收；测试端口 18211，专用容器已清理。

**验收：** 第二台设备可登录使用；web `/data/index.json` 和旧 Markdown 不返回内容；容器重建后数据仍在；stop/start 不删除卷。

### T12：发布前完整验收

**状态：** 已完成，当前进度 **12/12**。完整回归、参考资源限制下的性能基准、恢复与 LAN 验收证据见 [验证报告](verification-report.md#t12发布前完整验收完成)。尚未切换正式数据或发布。

**文件：** 完善 `e2e/{reading,admin,auth,recovery}.spec.ts`、fixtures、docs/verification-report.md；更新 README/docs 索引；不直接覆盖已有 docs/TODOS.MD。

- [x] 按 PRD FR-01 至 FR-08 执行矩阵，报告每项证据和实际结果，不能以单纯“构建成功”替代业务验收。
- [x] 执行登录/退出/改密/CSRF、旧数据四语言、旧链接、图片鉴权、版本竞争、全文搜索、导入幂等、损坏备份保护回归。
- [x] 构造 50 动漫/2,000 场景测试数据，在参考环境记录 100 次热请求 p95、内存和磁盘占用；接口性能未达标先修复再验收。
- [x] 执行前端 `pnpm lint && pnpm format:check && pnpm typecheck && pnpm test --run && pnpm build && pnpm test:e2e`；执行 backend `uv run ruff check . && uv run ruff format --check . && uv run pytest`。
- [x] `docker compose config --quiet` 校验配置，构建并重建容器，第二台 LAN 设备演示；停止 API 备份，切换全新数据目录恢复并逐文件校验。
- [x] 保存验收报告、目标设备配置、已知外链列表与残留限制；经用户审阅后再安排实际数据切换或发布。

**验收：** PRD 第 9 节全部完成；运行文档可由不熟悉项目的人复现。

## 5. 部署与运维目标命令

以下命令已按 T11 实现更新，首次部署请先阅读 [运行手册](deployment.md) 配置挂载权限。命令在仓库根目录执行；Compose 将 backend 工作目录设为 `/app`，其中存在 uv 及锁定运行环境。目录由部署者预先创建并授予容器用户写权限。初始化阶段 web/api 未运行。

```bash
cp .env.example .env
# 编辑局域网绑定地址、本地 DATA_DIR、BACKUP_DIR 和允许的站点来源
docker compose build
docker compose run --rm --no-deps api uv run alembic upgrade head
docker compose run --rm --no-deps api uv run python -m app.cli init-account
# 导入源只读挂载；先检查，后导入
docker compose run --rm --no-deps -v "$PWD/content-legacy:/legacy:ro" api uv run python -m app.cli import-content --source /legacy --dry-run
docker compose run --rm --no-deps -v "$PWD/content-legacy:/legacy:ro" api uv run python -m app.cli import-content --source /legacy
docker compose up -d
docker compose ps
```

备份约定：API 停止后才执行，不使用仍在写入的数据库文件直接打包。备份期间阅读不可用，适合个人维护窗口。

```bash
docker compose stop api
docker compose run --rm --no-deps api uv run python -m app.cli backup
docker compose up -d api
```

恢复约定：备份名按实际结果替换；非空目标通过 CLI 明确的 replace 模式才允许覆盖，先备份当前内容。新卷演练通过 `.env` 的 DATA_DIR 指向新的本地目录。停止 API 后修改目录需使用 up 重建挂载配置。

```bash
docker compose stop api
docker compose run --rm --no-deps api uv run python -m app.cli restore --archive /backups/备份文件.zip
docker compose up -d api
```

升级顺序：停止 API → 备份 → 构建目标版本镜像 → 迁移 → 启动 API 并等待 ready → 启动 web → 快速回归。失败时保持旧备份，恢复旧镜像及对应数据库/媒体快照。不运行 `docker compose down -v` 清理常规环境。

## 6. 风险、回退和范围控制

| 风险                         | 处理与验证                                                    |
| ---------------------------- | ------------------------------------------------------------- |
| 多语言静默丢失               | 导入快照逐字段/逐语言对照；管理 schema 不使用回退值写回       |
| 登录后仍能从静态资源访问笔记 | 移出 public/data；构建内容检查 + 未登录直接 URL 测试          |
| SQLite 锁与网络盘不兼容      | 本地磁盘、单 worker、短事务、busy timeout；不支持网络盘数据库 |
| 媒体元数据与文件不同步       | 临时文件/原子操作/失败清理；引用和删除竞争测试                |
| 旧外链失效或无法离线         | 导入清单明确记录；手动本地化，不把旧外链可用性当成后端故障    |
| 备份不完整                   | 停写后复制，manifest 校验；用空卷真实恢复                     |
| 管理页扩张为复杂 CMS         | 无发布状态、审核、角色、版本中心；只实现本 PRD 功能           |
| 目标 NAS 架构或权限差异      | 最终验收补目标设备信息，构建对应平台并验证绑定卷权限          |

第一阶段先完成“登录后可阅读原内容”，第二阶段完成“可编辑维护”，第三阶段完成“可部署可恢复”。每阶段未验收不宣称下一阶段已完成，不把 PRD 的后续可选项自动加入首版。
