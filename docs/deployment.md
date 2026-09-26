# Docker 部署与运行（T11）

生产环境运行一个 FastAPI 容器和一个 Nginx 容器。浏览器通过同一地址读取网页、调用 API 和访问鉴权图片；只有 web 发布端口。SQLite、媒体与备份使用独立的本地磁盘目录，不放在 SMB/NFS 网络共享上。

## 准备环境

已确认目标主机：Ubuntu 24.04.2 LTS / x86_64，局域网 IP `192.168.66.204`，已使用 Docker 29.6.2 / Compose v5.3.1 验收。使用 Linux Docker Engine 与 Compose，或本地 Docker/Colima。支持镜像的 amd64/arm64 平台；目标 NAS 仍需现场验收。联网阶段准备镜像及依赖，构建后 API 使用镜像内虚拟环境且 uv 禁止同步/联网。外链图片仍依赖外网，可在管理页改为上传本地素材。

在仓库根目录执行：

```bash
cp .env.example .env
mkdir -p .local-data .local-backups
```

编辑 `.env`：

| 配置                              | 用途                                                  |
| --------------------------------- | ----------------------------------------------------- |
| `LAN_BIND_IP=127.0.0.1`           | 默认仅本机可访问；LAN 部署改成服务器实际局域网 IP     |
| `WEB_PORT=8080`                   | 浏览器访问端口                                        |
| `DATA_DIR` / `BACKUP_DIR`         | 已存在的独立本地目录，建议绝对路径                    |
| `APP_UID=10001` / `APP_GID=10001` | 容器运行身份，必须有数据与备份目录的写权限            |
| `APP_ALLOWED_ORIGINS`             | JSON 数组；填浏览器实际协议、主机、端口，不带末尾斜线 |
| `APP_COOKIE_SECURE=false`         | 直接局域网 HTTP 使用 false；HTTPS 使用 true           |

目标 Ubuntu 的 8080 已被其他服务占用，本次验证使用 `LAN_BIND_IP=192.168.66.204`、`WEB_PORT=18211`、`APP_ALLOWED_ORIGINS=["http://192.168.66.204:18211"]`。正式启动前再次确认端口空闲，浏览器访问 `http://192.168.66.204:18211`；若 IP 或端口改变，同步更新允许来源。根 `.env` 供 Compose 插值；容器内目录固定为 `/data`、`/backups`，不会使用开发用的 `APP_DATA_DIR` 相对路径。

Linux 上仅对刚创建的两个专用目录设置所有权（已有数据迁移先备份；如使用绝对路径，将命令中的目录替换为实际 `DATA_DIR/BACKUP_DIR`）：

```bash
sudo chown 10001:10001 .local-data .local-backups
sudo chmod 700 .local-data .local-backups
```

macOS 的目录权限经虚拟机转译，以容器实际读写检查为准。不要使用 `chmod 777`。Compose 不自动建立拼错或不存在的挂载源目录。

## 构建与首次初始化

主机先执行完整私有内容检查；Docker 构建上下文不接收 `content-legacy`，容器内仅做路径检查，不宣称已对未接收的内容进行指纹比较。

```bash
pnpm install --frozen-lockfile
pnpm build
pnpm verify:private-build
docker compose config --quiet
docker compose build
docker compose run --rm --no-deps api uv run alembic upgrade head
docker compose run --rm --no-deps api uv run python -m app.cli init-account
```

账号与密码采用交互输入，密码不写在命令行或 `.env`。自动化可以只读挂载 secret 文件，使用 `--username` 与 `--password-file`；secret 文件需允许配置的 UID/GID 读取（例如受限目录内设为该组可读的 0640），操作后妥善移除，不把它放入仓库或镜像。

如果需要导入旧内容，仅在一次性命令中只读挂载：

```bash
docker compose run --rm --no-deps -v "$PWD/content-legacy:/legacy:ro" api uv run python -m app.cli import-content --source /legacy --dry-run
docker compose run --rm --no-deps -v "$PWD/content-legacy:/legacy:ro" api uv run python -m app.cli import-content --source /legacy
```

无论是否导入旧内容，初始化后都执行：

```bash
docker compose up -d --wait
docker compose ps
```

API 默认入口先迁移，迁移失败不会启动 Uvicorn。CLI 命令绕过默认启动流程，执行自己的维护锁逻辑。Nginx 等待 API readiness 通过后启动；健康检查只表示服务与数据结构可用，不代替人工创建账号。生产只有一个 worker，不启用热重载。

日常改密：登录后进入“管理 → 系统 → 修改密码”，成功后全部设备需重新登录。

浏览器访问配置的地址，创建笔记、上传图片、退出后验证图片不可匿名读取。第二台局域网设备使用服务器 IP，不能用它自己的 `localhost`。不向路由器配置公网端口转发。

## 备份、恢复与重建

详细范围、校验、版本要求和指针回退见 [备份恢复手册](backup-restore.md)。API 运行时离线维护会被锁拒绝。

```bash
docker compose stop api
docker compose run --rm --no-deps api uv run python -m app.cli backup
docker compose up -d --wait
```

恢复到空的新目录时，先停止 API，创建新目录并授予同一 UID/GID 权限，然后修改 `.env` 的 `DATA_DIR`。备份目录保持不变。不要先初始化空目录。包名换成真实成功结果：

```bash
docker compose run --rm --no-deps api uv run python -m app.cli restore --archive /backups/备份文件.zip
docker compose up -d --force-recreate --wait
```

已有目标必须显式添加 `--replace`，程序先成功备份旧数据，再验证并切换。恢复撤销所有会话，使用备份内的账号密码重新登录。恢复不重命名 bind mount 根目录，旧 generation 留作回退；修改挂载后需要 `up --force-recreate`，不能仅 `restart`。

一般重建：

```bash
docker compose up -d --force-recreate --wait
```

停启和删除容器不会删除 bind 目录，但不要手工删除数据目录。升级顺序：停止 API → 使用旧镜像备份 → 保存旧镜像版本 → 构建新版本 → `up -d --wait` → 登录、阅读、上传与搜索回归。失败时停止服务，使用原镜像和兼容备份恢复，不假定数据库降级能保留全部数据。代码与部署 `.env`、TLS 配置要另行保存，备份包不包含它们。

## HTTP、HTTPS 与上传限制

局域网 HTTP 使用 `APP_COOKIE_SECURE=false`；如在前方部署 HTTPS 终止代理，设置 `APP_COOKIE_SECURE=true`，允许来源使用浏览器看到的 `https://` 地址。入口不信任任意代理转发头，鉴权使用明确的 Origin 配置。Nginx 对 API/媒体/健康响应设置 `no-store`，不缓存登录响应，也不公开挂载媒体。

默认 API 接受最大 10 MiB 的文件，Nginx 请求体上限 12 MiB，预留 multipart 开销。修改 `APP_UPLOAD_MAX_BYTES` 时同步调整 `ops/nginx.conf` 的 `client_max_body_size` 并重建 web；图片像素限制由 `APP_UPLOAD_MAX_PIXELS` 控制。

## 开发模式

仅显式指定覆盖文件时启用热重载；不会作为生产默认。先按前述命令迁移、初始化账号：

```bash
docker compose -f compose.yaml -f compose.dev.yaml up -d --build
```

web 通过 Vite 代理 API，访问端口仍由 `WEB_PORT` 控制。后端代码和前端源文件只读挂载；依赖变动后重建镜像。切回生产时使用 `docker compose up -d --build --force-recreate`。

## 常见故障

| 现象                     | 检查与处理                                                                                             |
| ------------------------ | ------------------------------------------------------------------------------------------------------ |
| 无法连接 Docker          | 启动 Docker 服务；Colima 用户执行 `colima start`                                                       |
| 挂载目录不存在或无权限   | 检查 `DATA_DIR/BACKUP_DIR`、UID/GID 与本地磁盘；不扩大权限到全局可写                                   |
| readiness 失败、反代 502 | `docker compose logs --tail=100 api web`；检查迁移错误、数据布局、磁盘空间；修复后重新启动             |
| 提示数据卷正在使用       | 停止所有持有相同数据目录的 API/维护进程；不要绕过锁                                                    |
| 登录/写请求 403          | 浏览器地址须与 `APP_ALLOWED_ORIGINS` 精确匹配；保存配置后重建 API                                      |
| HTTP 登录不保持          | HTTP 不应设置 Secure Cookie；切 HTTPS 时再启用                                                         |
| 上传 413                 | 检查 Nginx 请求体上限与 API 文件上限；大像素图片也会被拒绝                                             |
| 磁盘满或备份失败         | 先释放无关文件空间、检查备份卷写权限；不要删除活动 generation 或把临时包当成功包                       |
| 端口冲突                 | 选择空闲 `WEB_PORT` 并同步 Origin；不要停止不相关服务                                                  |
| 第二台设备无法访问       | 检查绑定的 LAN IP、端口、防火墙及 AP 客户端隔离；服务器和设备须能互通                                  |
| 忘记密码                 | 停止 API，运行 `docker compose run --rm --no-deps api uv run python -m app.cli reset-password`，再启动 |

Compose 的健康依赖和挂载行为依据 [Docker 官方文档](https://docs.docker.com/reference/compose-file/services/)；uv 锁定安装及容器运行方式依据 [uv 官方文档](https://docs.astral.sh/uv/guides/integration/docker/)。当前实测结果及未验证环境见 [验证报告](verification-report.md)。

## 本机隔离演练

已构建镜像后，可使用项目的验收脚本重复执行初始化、导入、反代鉴权、API 地址变化、备份和全新卷恢复。脚本固定使用专属项目 `learn-ja-t11`，默认使用本机端口 `18081`、`output/docker-t11/` 下的新目录和虚构测试账号；发现该项目已有容器时拒绝执行。不要将正式服务命名为此验收项目。

```bash
docker compose -p learn-ja-t11 build
python3 scripts/verify-docker.py
```

脚本结束清理本次容器，保留测试数据及备份供查看，并删除临时测试密码文件。目录初始化仅在一次性测试容器添加 CHOWN 能力，正式 API 保持非 root 且移除全部 Linux capabilities。该脚本不能代替第二台设备的浏览器验收；本轮已另外完成 Mac → Ubuntu 的真实 Chrome 验收。测试容器已清理，当前不是持续运行的正式站点。

目标机演练可通过 `DOCKER_TEST_BIND_IP`、`DOCKER_TEST_PORT`、`DOCKER_TEST_SOURCE` 指定实际 LAN 地址、空闲端口和独立导入目录。本次使用 `192.168.66.204`、`18211` 与新建的虚构内容目录，仅上传代码和虚构数据，没有传输原学习内容、环境凭据或正式数据库。默认导入源仍是本机 `content-legacy`，在其他设备执行前应明确选择合适的演练源。

## 规模性能复测

在仓库根目录运行 `uv run --project backend --frozen python scripts/verify-performance.py`。脚本创建临时合成数据和独立本机 HTTP 服务，不读取现有学习数据，结束后清理服务与数据，默认结果写入 `output/t12-performance.json`；可用 `PERFORMANCE_REPORT` 改变结果路径。失败或超出 p95 阈值以非零退出。

为了复现本轮 2 核 CPU / 4 GiB 内存限制，先构建独立验收镜像，再运行以下命令（工作目录为仓库根目录）：

```bash
mkdir -p output
docker compose -p learn-ja-t11 build api
docker run --rm --name learn-ja-t12-performance \
  --cpus=2 --memory=4g --network=none \
  --user "$(id -u):$(id -g)" --entrypoint python \
  -v "$PWD/scripts/verify-performance.py:/workspace/scripts/verify-performance.py:ro" \
  -v "$PWD/backend/app:/workspace/backend/app:ro" \
  -v "$PWD/backend/migrations:/workspace/backend/migrations:ro" \
  -v "$PWD/backend/alembic.ini:/workspace/backend/alembic.ini:ro" \
  -v "$PWD/output:/workspace/output" \
  learn-ja-t11-api /workspace/scripts/verify-performance.py
```

数据为 50 动漫、2,000 场景、2,000 张合成 JPEG；每场景均有 Markdown，半数含四语言，剩余验证语言回退。四种语言分别测动漫列表、场景列表、详情、全命中搜索、无命中搜索；每项 10 次预热、100 次计时，共 2,000 次计时请求。报告包含所有采样值、p95、RSS、磁盘和 cgroup 限制。

该测试使用容器内回环 HTTP，包含鉴权与响应传输，不包含图片传输和真实 LAN 延迟。合成纯色 JPEG 的压缩率不代表真实截图；参考资源限制不等于所有 NAS 的性能承诺。实际结果见 [验收报告](verification-report.md#规模性能)。
