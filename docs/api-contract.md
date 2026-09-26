# API 契约 v1

本契约对应 [PRD v2](PRD.md)。T04 增加动漫与场景的阅读、管理和搜索 API；健康检查与认证沿用 T02–T03。T05 已实现媒体接口，T10 已实现系统信息接口，未实现端点不以空响应冒充成功。业务 OpenAPI schema 随所属任务逐步补齐。

## 1. 协议与公共约定

- 业务前缀 `/api/v1`；媒体读取 `/media/{id}`；健康检查 `/health/live`、`/health/ready`。JSON 使用 UTF-8。
- JSON 字段采用 camelCase；Python schema 内用 snake_case + alias。请求与响应 schema 分开，写入时未知字段返回 422，避免静默丢弃。
- 日期为 UTC ISO 8601，例如 `2026-09-18T00:00:00Z`。分页和计数均为整数。
- 服务端为每个请求生成 UUID，并在 `X-Request-ID` 响应头返回；不直接信任客户端传入的任意值。错误体的 requestId 与响应头相同。
- 成功读取单实体返回该对象，不再包一层 data；阅读列表返回 `{ "items": [] }`；管理列表返回 items/total/page/pageSize。
- 创建成功 201，修改成功 200，删除/退出成功 204 且无响应体；资源不存在 404。
- 生产入口同源，不需要开放跨域。开发前端在 T07 通过 Vite 代理 `/api`、`/media`；允许来源配置用于认证写请求检查，不意味着自动开启任意 CORS。

### 统一错误

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "请求参数不符合要求",
    "fields": [{ "field": "body.title.zh-CN", "message": "标题长度不能超过 200 个字符" }],
    "requestId": "f17d2d4f-75d7-42fb-8122-75ff92e80262"
  }
}
```

fields 为可选的字段错误数组，格式为 field/message。数组路径以点号和下标表示，例如 `body.tags.zh-CN.0`。校验错误不能原样回传 Pydantic 的 input 或 ctx，也不能在消息中包含密码、原始笔记、内部路径或 SQL。框架 404/405、参数校验、业务错误及未处理异常统一到上述结构。

| HTTP | code 约定                                       | 含义 / 客户端行为                              |
| ---- | ----------------------------------------------- | ---------------------------------------------- |
| 400  | BAD_REQUEST                                     | 请求无法解析或语义不正确                       |
| 401  | UNAUTHENTICATED                                 | 未登录/会话到期，保留当前表单后重新登录        |
| 403  | FORBIDDEN                                       | 来源或 CSRF 校验未通过，不自动重试             |
| 404  | NOT_FOUND                                       | 资源不存在，显示空状态                         |
| 405  | METHOD_NOT_ALLOWED                              | 路径存在但不支持该方法                         |
| 409  | VERSION_CONFLICT                                | 版本过期，保留输入并提示重新读取               |
| 409  | RESOURCE_IN_USE                                 | 动漫仍有场景/素材仍有引用                      |
| 409  | DUPLICATE_ID                                    | 创建的 ID 已存在                               |
| 413  | PAYLOAD_TOO_LARGE                               | 超出上传/请求大小限制                          |
| 415  | UNSUPPORTED_MEDIA_TYPE                          | 文件格式不受支持                               |
| 422  | VALIDATION_ERROR                                | 参数、字段、枚举、文件解码或版本头不合法       |
| 429  | RATE_LIMITED                                    | 登录限流，响应可带 Retry-After 秒数            |
| 500  | INTERNAL_ERROR                                  | 未预期错误，仅返回通用提示与 requestId         |
| 503  | NOT_READY / STORAGE_UNAVAILABLE / DATABASE_BUSY | 未迁移/存储异常/数据库忙，客户端可提示稍后重试 |

T02 只实现此表中框架与健康检查需要的错误，不提前加入尚不存在的业务分支。最终代码中的 health 子错误码以本文件第 2 节为准。

## 2. 健康检查（T02）

### GET `/health/live`

只确认进程能响应，不连接数据库、不写入存储。200：

```json
{ "status": "ok" }
```

### GET `/health/ready`

依次检查数据布局、实际读写能力、数据库可读取、已执行迁移与代码期望 heads 一致；失败返回 503 和统一错误体。健康请求不得自动创建数据目录、数据库或执行迁移。

期望已迁移且依赖可用时 200：

```json
{ "status": "ready" }
```

T03 的 `initial` revision 创建账号和会话表，T04 的 `catalog` revision 增加动漫和场景表，T05 的 `media` revision 增加素材与引用表；运行 `alembic upgrade head` 后，版本匹配且存储可写时 ready 返回 200。空卷、无代码 head、未升级或不可写均返回 503。测试使用隔离的迁移目录验证版本缺失与落后，不把测试 revision 写入正式目录。

不可用时返回 `503`，code 为 `NOT_READY`，message 为“服务尚未就绪”。不包含绝对路径、目录权限细节、SQL 或异常堆栈。细节仅由服务端诊断。

## 3. 公共内容数据类型（T04）

- locale 枚举：`zh-CN`、`zh-TW`、`en-US`、`ja-JP`。阅读 query 缺省 zh-CN，非法值返回 422。
- `LocalizedText`：通用 string 或上述 locale 为键的字典；`LocalizedTags`：通用 string[] 或 locale → string[]。
- 各语言键可缺失；管理接口保存原值，不能把语言回退结果写回。顶层可选字段可为 null，语言字典内的值允许为对应类型或 null；null 表示缺失并触发回退。
- 保留旧语义：当前语言 → zh-CN 的查找仅在缺失/null 时回退，因此显式空字符串/空数组阻止继续回退；最后才使用首个非空文本或首个数组。具体正文导入规则见 PRD FR-07。
- `episode`：number、string、locale → number/string/null 或 null；`order`：有符号 32 位整数或 null（-2,147,483,648 至 2,147,483,647），null 排在已设值之后，同值按 ASCII ID 升序。
- ID：1–128 个 ASCII 字母、数字、短横线或下划线；创建省略时由服务端生成 UUID，创建后不能修改。
- title 每语言最多 200 字符；summary 每语言最多 10,000 字符；description 每语言最多 200,000 字符；tags 每语言最多 30 项、每项 50 字符；URL 最多 2,048 字符；imageAlt 每语言最多 2,000 字符、episode 文本最多 200 字符，数字允许有限整数或小数，绝对值不超过 2⁵³−1，不接受布尔值。
- 动漫至少一种非空标题；场景标题和正文可空；动漫必须有封面、场景必须有主图。
- `createdAt` / `updatedAt` / `version` 为服务端字段。PUT 的 version 是比较条件，不代表客户端自行分配新版本。
- 本地图片与外链二选一：例如 `coverMediaId` 和 `coverUrl` 不得同时非空；外链只接受 HTTP(S) URL，不由服务端代理抓取。阅读响应统一输出可浏览的 coverUrl/imageUrl/thumbUrl；本地媒体形如 `/media/素材ID`。

### T05 的内容与素材约束

本地 mediaId 必须指向 ready 状态且文件可读取的素材。Markdown 图片按 AST 解析，内部目标必须为规范 `/media/{id}`；所有语言均建立引用，代码示例不计入引用。外部图片只接受 HTTP(S)，不由后端抓取。内容、版本及引用在同一写事务内更新，失败全部回滚。

新建/编辑的语言字典统一按 zh-CN、zh-TW、en-US、ja-JP 保存；导入旧数据时将由 T06 保留原字段键顺序。阅读回退时先读取指定语言、再 zh-CN（均只跳过缺失/null），最后按持久化顺序寻找首个非空文本或首个数组。管理接口返回原值，不把回退结果保存为翻译。

排序使用 ASCII 二进制顺序，例如 `A < Z < _ < a`；与原浏览器 localeCompare 对大小写及标点的区域排序可能不同。场景 order 相同时、上下篇导航及跨动漫搜索均使用同一规则。列表元数据不包含 Markdown 正文，内容 API 禁止缓存。

## 4. 认证与会话（T03）

以下接口除登录外均需会话；所有其他业务/媒体接口也需会话。健康检查可匿名读取。

### POST `/api/v1/auth/login`

```json
{ "username": "个人账号", "password": "此处输入实际密码" }
```

成功 200，设置 HttpOnly、SameSite=Lax、Path=/ 的不透明会话 Cookie（名称 `learn_ja_session`），返回与 session 接口相同的对象。会话随机 token 只在 Cookie 中，数据库仅存哈希。HTTP 局域网配置 Secure=false，HTTPS 配置 Secure=true。

```json
{
  "username": "个人账号",
  "expiresAt": "2026-09-25T00:00:00Z",
  "csrfToken": "服务端生成的随机字符串"
}
```

凭据错误返回统一 401，不区分用户名不存在与密码错误；超过速率返回 429，并通过 `Retry-After` 返回等待秒数。窗口为 300 秒：同 IP + 用户名最多 5 次失败/处理中尝试，同 IP 跨用户名总计最多 20 次；成功释放本次占用，进程重启清空计数。登录验证允许来源，成功会话按配置固定到期，默认 7 天，读取不续期。无注册接口，无默认密码。用户名 1–64 字符，不允许首尾空白和控制字符；登录密码 1–128 字符，新建/修改/重置密码 12–128 字符，不自动裁剪空格。

### GET `/api/v1/auth/session`

返回上述会话摘要及 CSRF token；无效会话 401。禁止缓存登录和会话响应，使用 `Cache-Control: no-store`。

### POST `/api/v1/auth/logout` 与 PUT `/api/v1/auth/password`

退出撤销当前会话并清除 Cookie，204。改密请求：

```json
{ "currentPassword": "输入原密码", "newPassword": "输入新密码" }
```

改密成功撤销所有会话、清除 Cookie，204，前端转入重新登录。终端重置密码同样撤销全部会话。

除登录的来源检查外，所有写请求使用 Cookie + `X-CSRF-Token`，同时校验 Origin/允许来源；不能只在前端保护按钮。来源缺失的非浏览器请求必须显式提供被允许的 Origin，管理 CLI 直接使用服务层，不伪造浏览器认证。

## 5. 阅读接口（T04/T07）

### 动漫列表与详情

`GET /api/v1/library/animes?locale=ja-JP`：

```json
{
  "items": [
    {
      "id": "demo",
      "title": "君の名は。",
      "summary": "日语学习场景合集",
      "tags": ["电影"],
      "coverUrl": "/media/a0bcdb38-3a1f-4c0c-9934-e851cafc314b",
      "sceneCount": 2
    }
  ]
}
```

`GET /api/v1/library/animes/{id}?locale=` 返回同结构的单个动漫对象。首页继续在前端按标题过滤；场景数由服务端返回。

### 场景元数据列表与搜索

`GET /api/v1/library/animes/{id}/scenes?locale=` 返回 `{ items: SceneSummary[] }`，字段如下。顺序按 order/id；列表不包含 description 正文。

```json
{
  "id": "demo-scene-01",
  "animeId": "demo",
  "title": "一句话拆解",
  "imageUrl": "/media/01891f9a-6f12-4ca6-90bf-f57ac5713974",
  "thumbUrl": null,
  "imageAlt": "用于学习的场景截图",
  "tags": ["语法"],
  "episode": "电影",
  "order": 1,
  "createdAt": "2026-09-18T00:00:00Z",
  "updatedAt": "2026-09-18T00:00:00Z"
}
```

`GET /api/v1/library/search?q=もう一回&locale=ja-JP` 返回同样的轻量列表。检索当前语言回退后的动漫标题、场景标题/标签/Markdown；关键词 trim 后按整段 casefold 子串匹配，`%` 与 `_` 不是通配符，空串返回 items=[]。不同动漫的结果按 animeId、order、id 稳定排序。首版不做服务端阅读分页，验收规模为 2,000 场景；管理分页另见下文。

### 场景详情

`GET /api/v1/library/scenes/{id}?locale=` 返回 SceneSummary 全部字段，加上：

```json
{
  "description": "# 原句\n\nもう一回、言って。",
  "prevSceneId": null,
  "nextSceneId": "demo-scene-02"
}
```

description 为已解析语言的 Markdown 字符串或 null，不暴露原服务器 Markdown 路径。上下篇仅在所属动漫内计算；首/尾分别为 null。前端适配层可映射到现有 useScene 的 markdown/nav 输出，避免改动阅读布局。

## 6. 管理接口（T04/T08/T09）

所有写入使用显式事务，同时维护媒体引用及版本；写成功后前端重新取数，不自动重试非幂等创建请求。

### 列表与详情

- `GET /admin/animes?q=&page=1&pageSize=20`：标题子串过滤。
- `GET /admin/scenes?animeId=&q=&page=1&pageSize=20`：按所属动漫及标题/标签过滤。
- 管理过滤默认匹配所有已填写语言，不改变返回的原始多语言字段；空 q 不过滤。
- `GET /admin/animes/{id}`、`GET /admin/scenes/{id}`：编辑详情，返回原始语言值及媒体来源二选一字段、版本和时间。
- 上述路径均带 `/api/v1`；page 从 1 开始，pageSize 默认 20、上限 100。非法值 422，越界页返回空 items，保留 total；列表按 updatedAt 降序、id 升序。

```json
{ "items": [], "total": 0, "page": 1, "pageSize": 20 }
```

动漫列表包含 sceneCount；场景列表不包含长正文，只在详情读取完整描述。列表保留版本以支持删除校验。

### 创建与更新

`POST /admin/animes` 示例：

```json
{
  "id": "demo",
  "title": { "zh-CN": "示例动漫", "ja-JP": "サンプル" },
  "summary": { "zh-CN": "学习笔记合集" },
  "tags": { "zh-CN": ["电影"] },
  "coverMediaId": "a0bcdb38-3a1f-4c0c-9934-e851cafc314b",
  "coverUrl": null
}
```

`POST /admin/scenes` 示例：

```json
{
  "id": "demo-scene-01",
  "animeId": "demo",
  "title": { "zh-CN": "一句话拆解" },
  "imageMediaId": "01891f9a-6f12-4ca6-90bf-f57ac5713974",
  "imageUrl": null,
  "thumbMediaId": null,
  "thumbUrl": null,
  "imageAlt": { "zh-CN": "场景截图" },
  "description": { "zh-CN": "## 原句\nもう一回、言って。" },
  "tags": { "zh-CN": ["语法"] },
  "episode": { "zh-CN": "电影" },
  "order": 1
}
```

创建响应为完整管理对象，含 version=1 和时间。`PUT /admin/animes/{id}`、`PUT /admin/scenes/{id}` 为完整编辑保存：请求体使用相应创建字段（不含 id），加 version。可选字段省略/null 表示清空，必须包含必填内容；编辑器应提交完整表单。缺失/不合法 version 返回 422，不匹配当前版本返回 409 VERSION_CONFLICT；成功后版本加一。

更新不能覆盖 createdAt 或接受客户端 updatedAt。变更 animeId 必须引用真实动漫，两侧列表/计数与导航在下一次读取时一致。媒体 ID 必须存在且可引用；Markdown 解析规范 `/media/{id}` 图片链接并检查引用。

### 删除

`DELETE /admin/animes/{id}`、`DELETE /admin/scenes/{id}` 提交 `If-Match: "3"`（带引号的十进制版本）。缺失/不合法返回 422，过期返回 409，资源不存在 404。动漫有场景时返回 409 RESOURCE_IN_USE；场景删除不删除素材。成功 204。

## 7. 素材接口（T05/T09）

- `POST /api/v1/admin/media`：multipart/form-data，字段名 file。只接受可解码的 JPEG/PNG/WebP，单文件 ≤10 MiB、像素 ≤4,000 万。成功 201，返回 Media 对象。
- `GET /api/v1/admin/media?page=1&pageSize=20&unused=true`：分页按 createdAt 降序/id 升序；省略 unused 返回全部，true 仅未引用；响应含每项引用摘要，便于显示使用位置。
- Media：id、url（`/media/{id}`）、originalName、mimeType、size（字节）、width、height、checksum（SHA-256）、createdAt、status（ready/deleting）、referenceCount、references（ownerType/ownerId/field）。不返回 storageKey 或真实文件路径。
- `DELETE /api/v1/admin/media/{id}`：无可编辑版本，不要求 If-Match；在服务端事务中检查引用，仍在使用时 409 RESOURCE_IN_USE，删除成功 204。磁盘删除失败不能返回虚假成功。
- `GET /media/{id}`：同源 Cookie 鉴权，返回图片字节及真实 MIME、`X-Content-Type-Options: nosniff`；私有缓存，首版采用 `Cache-Control: private, no-store`，避免注销后仍读取缓存副本。无会话 401、不存在 404。

上传仅接受一个 file 文件，不接受额外字段。扩展名、声明 MIME 与实际格式必须一致（不符 415）；损坏或动画图片返回 422，文件或像素超限返回 413。请求体额外允许 64 KiB multipart 开销。上传先验证登录和 CSRF，再解析请求；异常与截断上传均关闭临时文件。

随机文件以 0600 权限创建，同目录硬链接原子发布后删除临时名，文件与目录同步后提交元数据。存储文件系统须支持硬链接；目标已存在时拒绝覆盖。数据库失败清理本次创建的文件，未引用的成功上传由用户手动删除。

引用按 ownerType/ownerId/field 去重；field 为 cover/image/thumb/description 或 description.<locale>。删除引用中的素材返回 409，错误字段列出使用位置。删除先提交 deleting 状态，随后删除文件和元数据；磁盘或后续提交失败时保留可诊断状态，可修复存储问题后重复 DELETE 完成清理。deleting 素材不能被新内容引用，读取返回 404。写事务协调并发引用和删除。

## 8. 系统信息（T10）

`GET /api/v1/admin/system` 需要有效会话，响应使用 `Cache-Control: no-store`。返回 `appVersion`、`databaseVersion`、`counts`（`animes`、`scenes`、`media`）、`mediaBytes`、`lastBackup`（null 或 `{name, createdAt, size}`）。大小单位为字节，最近备份按清单创建时间排序。只返回备份包名，不返回绝对目录与凭据。

备份/恢复为停 API 后运行的 CLI，不设置远程恢复 HTTP 接口。CLI 已实现，契约和操作步骤见 [备份与恢复](backup-restore.md)；Docker 命令在 T11 补充。

## 9. 实现与契约一致性检查

- T02：健康响应和通用错误具有 Pydantic response models，可导出实际 OpenAPI；生产默认关闭 docs/redoc/openapi HTTP 路由，开发显式开启。
- T03–T05：按上述方法/路径/别名/状态码逐个增加 schema、路由与测试。所有未实现端点保持 404，不创建返回成功的占位路由。
- T07：从真实 OpenAPI 生成 TypeScript 类型并检查漂移，前端管理和阅读模型分别映射；不手工维护另一套冲突 schema。
- 输入类型、版本冲突和 locale 边界的测试必须验证真实错误体，不能仅判断“非 200”。

基础实现依据 [FastAPI 生命周期](https://fastapi.tiangolo.com/advanced/events/)、[SQLAlchemy SQLite 方言](https://docs.sqlalchemy.org/en/20/dialects/sqlite.html)、[Alembic ScriptDirectory](https://alembic.sqlalchemy.org/en/latest/api/script.html) 和 [Pydantic Settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/)。本文其余产品行为是本项目约定。

## 10. 实现参考

密码哈希使用 [argon2-cffi 的 Argon2id PasswordHasher](https://argon2-cffi.readthedocs.io/en/25.1.0/api.html)，实际依赖版本以 `backend/uv.lock` 为准。限速使用服务端连接来源；Uvicorn 的可信代理范围按[官方配置说明](https://www.uvicorn.org/settings/)明确限定，直连模式禁用代理头解析。

Markdown 图片目标使用 [markdown-it-py 的 CommonMark token 解析](https://markdown-it-py.readthedocs.io/en/latest/using.html)，实体、标点转义与引用式图片均按解析后的地址检查；代码块及行内代码不会作为素材引用。

## 10. 旧内容导入 CLI（T06）

在 `backend/` 执行 `uv run python -m app.cli import-content --source ../content-legacy --dry-run`，预检不创建数据库或存储目录。报告包含条目数量、输入摘要、逐文件 SHA-256、外链清单、逐条错误与未引用 Markdown 提示。退出码 0 表示预检成功，1 表示失败。

执行 `uv run alembic upgrade head` 后去掉 `--dry-run` 正式导入。`importing` revision 串联 `media` 并增加导入清单表，保存原始索引和报告。整批内容在一个写事务内保存；内容库非空或已有其他摘要导入记录时拒绝新的输入摘要（删除全部内容也不重置一次性导入限制），已有同摘要清单返回 `status: noop`，不会覆盖后台编辑。账号和已上传素材可以保留。

`data/` 前缀按源根解析，拒绝逃逸；旧普通相对图片需通过 `--image-base-url https://图片域名/目录/` 显式给出基地址，外链不抓取。支持的源内图片转为鉴权素材，正文和图片引用在事务内建立。四语言正文先按旧规则解析内嵌文本，非空时优先使用，否则读取当前语言回退选中的 Markdown。原字段与有效结果保留用于比对。

该命令不提供 HTTP 上传索引接口。`content-legacy/` 不作为网站运行时源，不加入 web 构建上下文或静态产物。

## 11. 前端认证与契约生成（T07）

阅读前端使用同源 `/api/v1` 与 `/media`。统一客户端带 Cookie，写请求带内存中的 CSRF；GET 在网络错误或 502/503/504 时最多重试一次，写请求不自动重放。401 触发重新登录，422 字段错误和统一错误码保留在 API 错误对象中。

初次匿名访问受保护 Hash 路由会跳转登录，并只接受安全的站内回跳地址。已打开页面发生会话失效时保留组件挂载，通过重新登录弹窗恢复；旧请求或旧会话探测不能覆盖新认证状态。退出清空会话与阅读页面状态。页面参数变化取消旧请求；focus、登录恢复和写成功后重新取数，错误页可点击重试。

`pnpm generate:api` 从真实后端 OpenAPI 生成 `src/types/api-contract.ts`，工具固定为 openapi-typescript 7.13.0；`pnpm check:api` 以相同流程重新生成并比较，发生漂移即失败。无需开启公开 `/openapi.json` 或创建数据库。

## 12. T08 动漫管理前端

管理布局及动漫页面采用 lazy 路由，沿用 hash URL 与认证守卫。`src/features/admin/services/anime-service.ts` 使用生成契约和统一 HTTP 客户端，列表每页 12 条，标题查询传 `q`；编辑读取管理原始值，不使用阅读回退后的展示值。

创建提交 AnimeCreate，更新提交完整可编辑字段及当前 version，删除携带带引号的 If-Match。VERSION_CONFLICT 显示保留草稿和显式重新加载流程；RESOURCE_IN_USE 展示关联场景数量；DUPLICATE_ID/422 展示服务端字段错误。所有写操作都有重复提交保护，失败后不自动重放。

前端只接入动漫 CRUD，封面可填写外链或已有素材 ID；场景、素材与系统页面仍按后续任务实施。退出登录先等待编辑器草稿确认，保存期间拒绝退出；会话过期保持编辑器挂载，重新登录后保留输入。

## 13. T09 场景与素材管理前端

`scene-service.ts` 使用 SceneCreate/SceneUpdate/SceneAdminDetail 生成类型，列表传 q、animeId、page、pageSize（每页 12 条）；更新发送完整可编辑字段和 version，删除携带带引号的 If-Match。标题、图片说明、标签、集数和正文保持管理接口原始类型，不保存阅读回退值。集数数字使用数值控件，文本集数保留字符串。

`media-service.ts` 上传通过统一客户端发送 FormData，浏览器生成 multipart boundary；不手动设置 JSON Content-Type。素材列表分页和 unused 筛选，展示 references 的 ownerType、ownerId、field，引用条目可跳转编辑；引用中的素材前端禁用删除，后端仍执行最终并发引用检查。

封面、主图、缩略图及正文共用素材选择器，可选择已有素材或上传。正文插入 `/media/{id}`，保存后由后端解析任意语言的引用；上传成功但取消表单留下未引用素材。阅读和预览共用 MarkdownContent（react-markdown/remark-gfm），危险 URL 先过滤再解析图片地址，原始 HTML 不执行。

动漫选择器使用服务端标题搜索与分页加载更多，不限定前 100 条；失败后重试当前页，不跳过失败页。场景编辑和动漫编辑共享退出守卫，会话失效不卸载编辑器；新建/保存/上传/删除均依赖实际 API 返回结果。
