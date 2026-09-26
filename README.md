# Learn JA through Anime

这是一个部署在局域网的个人学习网站，用「动漫 → 场景」组织截图与学习笔记。React 阅读与内容管理页面连接 FastAPI 后端，使用单账号登录、SQLite 和本地图片存储，通过 Docker Compose 运行。学习源文件保留在非公开目录，阅读和图片访问均需登录。

需求见 [PRD](docs/PRD.md)，任务进度见 [实施计划](docs/IMPLEMENTATION_PLAN.md)，验收证据见 [验证报告](docs/verification-report.md)。12 项任务已完成，功能回归、性能与恢复验收通过；目标 Ubuntu 主机与 Mac 第二设备的局域网测试已通过。正式运行请按 [Docker 部署手册](docs/deployment.md) 初始化个人账号和数据目录；以下旧内容格式仅用于迁移比对。

## 开始

1. 按下方“后端运行与账号管理”初始化账号、迁移数据库并启动后端；如需导入旧库，先执行导入预检和正式导入。
2. 安装前端依赖：`pnpm install --frozen-lockfile`
3. 本地开发：`pnpm dev`，打开终端显示的地址，以个人账号登录。
4. 构建：`pnpm build && pnpm verify:private-build`
5. 预览：`pnpm preview`；仍需运行后端，并将实际预览来源加入后端 `APP_ALLOWED_ORIGINS`。

前端 dev/preview 将 `/api`、`/media`、`/health` 同源代理到 `http://127.0.0.1:8000`，可用 `API_PROXY_TARGET` 调整。Cookie 由浏览器管理，CSRF 仅保存在内存；退出清空页面数据。会话失效显示重新登录弹窗，保留当前进程内输入，刷新不保证恢复未保存输入。

运行 `pnpm generate:api` 从真实后端 OpenAPI 生成类型；运行 `pnpm check:api` 检查漂移。生成器版本锁定为 7.13.0，生成文件不得手工维护。脚本不要求启动后端或初始化数据库。

## 国际化与主题

- 国际化语言：`zh-CN`、`zh-TW`、`en-US`、`ja-JP`
- 主题模式：`light`、`dark`
- 使用方式：在顶部 Header 中直接切换语言和主题
- 持久化：
  - 当前语言保存在 `localStorage['app.locale']`；首次自动兼容迁移旧 `i18nextLng`，已有新键优先
  - 主题保存在 `localStorage['app.theme']`
- 回退策略：
  - 语言回退：当前语言缺失时回退到 `zh-CN`
  - 数据回退：多语言字段缺失时优先取 `zh-CN`，仍缺失时取首个可用值

## 旧内容格式（迁移输入）

- 索引：`content-legacy/index.json`
- 场景描述（Markdown）：`content-legacy/scenes/*.md`
- 图片：使用第三方图床/CDN URL（不要把图片放进仓库）

旧相对图片地址在导入时通过 `--image-base-url` 指定原图床基地址。不要将迁移源重新放回 public，也不要在认证失败时回退读取它。

### `index.json` 多语言字段示例

```json
{
  "animes": [
    {
      "id": "demo",
      "title": {
        "zh-CN": "示例标题",
        "zh-TW": "示例標題",
        "en-US": "Demo Title",
        "ja-JP": "サンプルタイトル"
      },
      "summary": {
        "zh-CN": "简介",
        "en-US": "Summary"
      },
      "tags": {
        "zh-CN": ["示例", "电影"],
        "en-US": ["demo", "movie"]
      }
    }
  ],
  "scenes": [
    {
      "id": "demo-scene-01",
      "animeId": "demo",
      "title": {
        "zh-CN": "场景标题",
        "en-US": "Scene Title"
      },
      "descriptionPathByLocale": {
        "zh-CN": "data/scenes/demo-scene-01.zh-CN.md",
        "en-US": "data/scenes/demo-scene-01.en-US.md"
      }
    }
  ]
}
```

### 导入与隐私检查

源文件存放在 `content-legacy/`，原有 `data/scenes/...` 字段保持不变，由导入器按源根解析。该目录是历史输入，后续内容通过管理 API/管理页维护，不作为网站运行时数据源。

```bash
cd backend
uv run python -m app.cli import-content --source ../content-legacy --dry-run
uv run alembic upgrade head
uv run python -m app.cli import-content --source ../content-legacy
```

先检查 dry-run 报告再正式导入。正式导入要求空内容库；完全相同的输入重复执行为 no-op，变化后的输入不能覆盖已有编辑。

```bash
pnpm test:private-build
pnpm build && pnpm verify:private-build
```

web 构建上下文使用 `.dockerignore` 允许清单，排除迁移源、备份与数据库；Vite 开发服务也拒绝访问这些目录。原始源文件和含未提交改动的前端基线保存在本机 `.local-backups/t06-original-2026-09-20/`，文件只读，附 SHA-256 清单；该目录不提交、不构建。Git 基线为 `4c35250`，未创建发布提交。

## 样式与主题扩展

- 主题变量集中在：
  - `src/assets/styles/global.less`（`html[data-theme='light|dark']` 的变量定义）
  - `src/assets/styles/variables.less`（Less 变量到 CSS 变量映射）
- 扩展建议：
  - 新增颜色时优先在 `global.less` 声明 CSS 变量，再在 `variables.less` 暴露 Less 变量。
  - 页面样式优先使用变量，避免硬编码颜色导致明暗主题不一致。

## 文档索引

- 详细维护指南：`docs/i18n-theme-guide.md`
- 计划与任务清单：`docs/i18n-theme-update-plan.md`

## 部署

局域网 Docker 部署见 [运行手册](docs/deployment.md)。目标 Ubuntu 主机为 `192.168.66.204`；默认配置只绑定本机，部署时按手册调整。不要执行 GitHub Pages / Cloudflare Pages 静态发布。

## 质量检查与阅读基线

开发环境使用 Node 22.13+（22 LTS）或 Node 24+、pnpm 10；仓库记录的包管理器版本为 10.30.2。

```bash
pnpm install --frozen-lockfile
pnpm lint
pnpm format:check
pnpm typecheck
pnpm test --run
pnpm build
pnpm exec playwright install chromium
pnpm test:e2e
```

- `pnpm test` 开启单元测试监听；自动化检查使用 `pnpm test --run`。
- E2E 自动启动真实 FastAPI，使用临时数据库、临时测试账号和导入数据；不读取或修改日常数据库。需要本机 Python/uv 依赖就绪，4173/8765 端口空闲。
- E2E 启动当前 `dist` 的本地预览服务，因此源码变更后先运行 `pnpm build`；4173 端口需空闲。
- 基准截图位于 `e2e/snapshots/`，覆盖四个阅读页面 × 四语言 × 双主题 × 桌面/手机宽度。图床占位图由固定本地 fixture 响应，内容来自临时数据库的真实 API。T01 截图保留，T07 基线另存 `e2e/snapshots/t07/`。
- 当前基准生成于 macOS 的 Chromium；截图按操作系统分目录。在其他系统首次运行需人工审核后用 `pnpm test:e2e:update` 生成本平台基准；日常测试不会自动接受缺失或改变的截图。
- HTML 报告及失败 trace 位于 `output/playwright/`（忽略提交）；可以运行 `pnpm exec playwright show-report output/playwright/report` 查看。
- 历史文档、归档和学习内容不参与批量格式改写，防止改变迁移输入；应用、配置和测试代码均参与检查。
- 具体检查结果与旧版已知问题见 [验证报告](docs/verification-report.md)。

## 动漫管理（T08）

登录后点击“管理”进入 `#/admin/animes`，可按标题筛选、分页查看封面、场景数和更新时间，并新增、编辑或删除动漫。稳定 ID 创建后不可更改；封面支持外链或本地素材，可通过选择器上传或选择已有图片。

编辑器显示四语言原始值及完整度，保留通用值、缺失值、null 和显式空内容；切换语言不会自动填入阅读回退值。保存版本冲突时保留草稿，确认重新加载后才丢弃本地输入。有关联场景的动漫不能删除；删除冲突需刷新列表后重新确认。

未保存时，站内跳转、浏览器后退/刷新及退出登录均有保护；会话过期后重新登录保留当前草稿。草稿仅存在当前页面内存，不提供刷新后的草稿恢复。系统页已支持统计、最近备份摘要与修改密码。

## 场景、笔记与素材管理（T09）

在 `#/admin/scenes` 按动漫、标题或标签筛选场景。新建或编辑时选择所属动漫，填写各语言标题、图片说明、标签、集数和笔记正文，并设置主图、可选缩略图与排序值。集数支持数字和文本；排序通过整数 order 调整。Markdown 实时预览与阅读页使用同一渲染器，原始 HTML 不执行，危险 URL 被过滤。

封面、主图、缩略图和正文图片可从素材选择器上传或选择；正文插入规范的 `/media/{id}` 路径。上传接收 JPEG/PNG/WebP，单文件最大 10 MiB、最大 4,000 万像素，最终以服务器校验为准。上传成功后仍需显式保存表单，图片才与内容建立引用。

`#/admin/media` 展示上传记录、引用位置并可筛选未引用项。取消编辑留下的图片不会自动删除，可在此确认后清理；已被封面、截图、缩略图或任意语言正文引用的图片不能删除。删除场景不会同时删除图片。保存失败或版本冲突不会清空输入，重新加载前会再次确认。

## 后端运行与账号管理（T02–T10）

后端位于 `backend/`，使用 Python 3.12+、uv 和项目内 `.venv`。提供健康检查、统一错误、配置、迁移和个人账号认证；T04 增加动漫、场景、阅读及搜索 API，前端在 T07 接入。

首次配置时，在仓库根目录执行下面命令（已有 backend/.env 时保留原配置）：

```bash
cp -n .env.example backend/.env
cd backend
uv sync --frozen
uv run alembic upgrade head
uv run python -m app.cli init-account
APP_ALLOWED_ORIGINS='["http://localhost:5173","http://127.0.0.1:5173"]' uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1 --no-proxy-headers
```

- `GET http://127.0.0.1:8000/health/live`：200，`{ "status": "ok" }`。
- `GET http://127.0.0.1:8000/health/ready`：执行 `alembic upgrade head` 且存储可用后为 200；未迁移、结构落后或不可写时为 503 NOT_READY。是否已初始化账号不影响存储就绪状态。
- `/docs`、`/redoc`、`/openapi.json` 默认关闭；开发查看文档时显式设 `APP_DEBUG=true`。调试文档不是生产入口，Swagger UI 的外部资源离线可能无法加载。
- 应用启动与健康请求不建库、不跑迁移。`alembic upgrade head` 才负责初始化空数据目录；后续结构变更按增量 revision 执行。
- `.env` 从运行工作目录读取；本节所有后端命令均在 backend/ 执行。相对的 `APP_DATA_DIR`、`APP_BACKUP_DIR` 也按此目录解析。
- 当前 `APP_HOST/APP_PORT` 为配置基础；使用 uvicorn CLI 时实际绑定以 `--host/--port` 为准，单 worker 运行。Docker 入口自动迁移后启动单 worker，维护命令单独执行。

默认数据布局：

```text
backend/.local-data/
  current -> generations/生成的标识
  generations/生成的标识/
    app.db
    media/
```

`current` 必须指向受控的 generation 目录；异常非空目录、失效链接、外部指向不会被自动覆盖。SQLite 数据目录使用本机文件系统。备份/恢复 CLI 已实现；执行前停止 API，详细命令、范围与回退步骤见 [备份与恢复](docs/backup-restore.md)。

后端检查命令（仍在 backend/ 执行）：

```bash
uv run pytest tests/health.py -v
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

接口规范见 [API 契约](docs/api-contract.md)，任务结果见 [验证报告](docs/verification-report.md)。

### 初始化与重置密码

首次运行 `uv run python -m app.cli init-account`，按提示输入用户名、密码及确认密码。用户名为 1–64 字符，不允许首尾空白或控制字符；新密码为 12–128 字符，支持中文和空格，不会自动裁剪密码。没有默认账号或密码，重复初始化会报错并保留已有账号。

忘记密码时在 backend/ 运行：

```bash
uv run python -m app.cli reset-password
```

重置成功后所有设备上的旧会话失效。网页改密 API 同样撤销全部会话；退出只撤销当前会话。已有账号再次启动时只需迁移和启动服务，不重复初始化。

非交互环境通过 secret 文件提供密码，不接受 `--password` 参数：

```bash
uv run python -m app.cli init-account --username 个人账号 --password-file /run/secrets/account-password
uv run python -m app.cli reset-password --password-file /run/secrets/account-password
```

文件需为 UTF-8 单行文本，可带一个末尾换行；限制 1024 字节，并按相同密码长度规则校验。文件由部署者安全提供；CLI 不删除 secret 文件，也不输出密码。配置或迁移无效时命令失败，不自动建库或覆盖账号。

### 认证与代理边界

认证接口位于 `/api/v1/auth/`，包括 login、session、logout 和 password；具体请求见 [API 契约](docs/api-contract.md)。默认会话期限为固定 7 天，读取不会延长；Cookie 为 HttpOnly、SameSite=Lax，局域网 HTTP 用 `APP_COOKIE_SECURE=false`，HTTPS 设置为 true。

登录和所有写请求必须携带与 `APP_ALLOWED_ORIGINS` 精确匹配的 `Origin`。登录后的写请求还需提供 session 响应中的 `csrfToken`，放入 `X-CSRF-Token` 请求头。允许来源填前端实际使用的协议、主机及端口，不带末尾 `/`；新增局域网访问地址时同步更新该配置。前后端开发跨端口访问由同源代理接入。

登录限速采用单 worker 的线程安全内存计数：300 秒内同 IP + 用户名最多 5 次失败/处理中尝试，同 IP 跨用户名总计最多 20 次；成功释放本次占用，超限返回 429 与 Retry-After，重启清空计数。

本机与容器均使用 `--no-proxy-headers`，不信任客户端提供的转发头。经 Nginx 访问时，后端限速使用 Nginx 的连接来源，因此多台设备共享同一个 IP 限速桶；这符合单账号个人使用范围。不能配置 `--forwarded-allow-ips '*'` 将任意转发头当成真实 IP。

T06/T07 已移除公开静态数据并接入登录；阅读和素材请求均受后端会话保护。

### 动漫、场景与搜索 API（T04）

更新代码后，在 backend/ 执行 `uv run alembic upgrade head`，按 `initial → catalog` 升级，保留原有账号与会话。不要修改已执行的 migration。

登录后可以通过 `/api/v1/admin/animes` 和 `/api/v1/admin/scenes` 创建、编辑及删除内容；阅读端使用 `/api/v1/library/animes`、`/api/v1/library/animes/{id}/scenes`、`/api/v1/library/scenes/{id}` 和 `/api/v1/library/search?q=关键词&locale=zh-CN`。管理接口返回原始多语言值，阅读接口按字段回退。正文仅在详情中返回，搜索可命中正文或动漫标题。

更新提交完整表单及当前 `version`；删除传 `If-Match: "当前版本数字"`，例如 `If-Match: "1"`。版本过期返回 409，不覆盖已有内容。有场景的动漫不能直接删除，可先删除场景或修改场景的 animeId。列表分页支持 page/pageSize，场景管理支持 animeId 和标题/标签关键词过滤。

T05 已支持 JPEG/PNG/WebP 上传、鉴权读取、分页与未引用筛选，以及封面/截图/缩略图/多语言 Markdown 的引用保护。接口见 [API 契约](docs/api-contract.md#7-素材接口t05t09)。删除失败的素材保留 deleting 状态，修复存储问题后重复 DELETE 可恢复清理。T08/T09 已接入动漫、场景和素材管理网页。

```bash
uv run pytest tests/catalog.py tests/search.py tests/contract.py -v
```

### Git 中的代码与个人数据

`.gitignore` 排除本地迁移源 `content-legacy/`、`public/data/`、运行数据、备份、环境文件（保留 `.env.example`）、私钥和测试运行产物。忽略规则不会移除已经提交过的历史内容；不要将个人凭据或笔记加入版本库。

自动化测试改用 `e2e/fixtures/legacy-content/` 中的固定示例，它逐字节来自原 `4c35250` 提交的演示内容，不依赖个人迁移目录。`e2e/snapshots/` 是需随代码提交的验收基线；`output/` 中的日志、临时数据库和运行截图不提交。

新检出项目没有个人迁移源：可直接运行单元测试与 E2E；完整隐私指纹检查需先在本地准备 `content-legacy/`。无迁移源时只检查产物路径可显式运行 `node scripts/verify-private-build.mjs dist --without-source`，不能把它当成私人正文指纹检查。Docker 导入仅在实际需要迁移旧内容时执行。
