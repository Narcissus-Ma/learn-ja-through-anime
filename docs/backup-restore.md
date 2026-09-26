# 备份与恢复（T10）

本页适用于服务器本机 CLI。先停止 API 进程，等待其退出，再操作数据目录；前端可关闭。程序使用数据根目录 inode 上的进程锁，API、账号/导入命令与离线维护相互协调。不要绕过锁直接复制运行中的 SQLite 文件。

## 目录与备份范围

数据卷保持以下布局，恢复不会重命名挂载根目录：

```text
数据目录/
  current -> generations/当前代
  generations/
    当前代/app.db
    当前代/media/
    旧代/                # 恢复后保留，供回退
```

`APP_DATA_DIR` 指向数据卷，`APP_BACKUP_DIR` 指向独立备份目录。备份目录不能位于数据卷内部。示例命令在仓库的 `backend` 目录执行，使用项目 `.venv` 和 `uv`，不要全局安装依赖。Docker 命令与挂载权限见 [部署运行手册](deployment.md#备份恢复与重建)，实际挂载验收结果见 [验证报告](verification-report.md)。

备份只包含当前代数据库及全部本地媒体，包括尚未引用的文件；不包含旧代、旧备份、外部图片文件、环境变量、`.env`、反代配置和 TLS 证书。部署配置需另行保管。备份含账号密码哈希及私人笔记，应限制访问，完成后复制到另一台设备；同盘副本不能抵御磁盘损坏。

## 创建备份

停止 API 后执行：

```bash
cd backend
uv run python -m app.cli backup
```

成功返回备份名称、UTC 创建时间和包大小。使用 SQLite backup API 创建一致数据库副本，核对数据库和媒体，再写临时 ZIP 并原子发布。中断留下的临时目录不作为成功备份显示；命令失败时先排查权限、磁盘空间、版本、素材完整性和 API 是否仍运行，不要把临时文件改名伪装为成功包。

## 备份包契约

ZIP 中包含 `manifest.json`、`app.db`、`media/文件标识`。格式版本为 1，当前应用版本为 0.1.0；恢复要求应用版本和 Alembic 结构版本与运行程序精确匹配。

| 清单字段                     | 内容                                   |
| ---------------------------- | -------------------------------------- |
| formatVersion                | 包格式版本                             |
| appVersion / databaseVersion | 应用版本和 Alembic revision            |
| createdAt                    | UTC 时间（含秒以下精度）               |
| files                        | 每个载荷文件的 path、size 和 sha256    |
| externalLinks                | 内容中的外链地址清单，文件本身不在包内 |
| excluded                     | 未备份的部署配置和历史目录类别         |

最多允许 100,000 个载荷文件、20 GiB 载荷和 16 MiB 清单。拒绝重复条目、越界路径、绝对路径、链接、特殊文件、清单与实际条目不符及校验失败。SHA-256 用于检查完整性，不是备份来源的签名，只恢复可信来源的包。

## 恢复到新目录

不要先执行初始化迁移；目标应为空目录。使用与备份匹配的应用版本，停止 API 后执行：

```bash
APP_DATA_DIR=/绝对路径/新的数据目录 uv run python -m app.cli restore --archive /绝对路径/备份目录/备份文件.zip
```

程序在目标 `generations` 下创建新代，校验包、SQLite integrity/FK、结构版本、本地素材文件与数据库引用。通过后清除全部会话，再原子切换 `current`。恢复后使用备份中的账号密码重新登录；旧 Cookie 不再有效。启动 API，检查 readiness、记录计数、抽样正文和本地图片。

## 替换已有数据

默认拒绝非空目标。确认需要替换时，先记录原指针并执行：

```bash
readlink /绝对路径/数据目录/current
uv run python -m app.cli restore --archive /绝对路径/备份目录/备份文件.zip --replace
```

`--replace` 先在配置的备份目录成功备份原库，再校验输入包。旧库无法正常备份时拒绝替换，不绕过该保护。切换前失败保留原指针；新代未成为活动目录前不会覆盖旧文件。切换后的旧代保留，不自动删除。

## 回退指针

仅在 API 已停止、明确记录了原 `generations/代名称`、且使用与旧库兼容的程序版本时操作。可使用以下脚本，在数据目录内部创建临时链接并原子替换 current；不移动数据卷根目录：

```python
from pathlib import Path
import os
import re
from uuid import uuid4

root = Path('/绝对路径/数据目录')
target = 'generations/原数据代名称'  # 填写恢复前记录的指针
if not re.fullmatch(r'generations/[A-Za-z0-9][A-Za-z0-9_-]{0,127}', target):
    raise ValueError('原指针格式不正确')
generation = root / target
if generation.is_symlink() or not (generation / 'app.db').is_file():
    raise ValueError('原数据代不存在或不安全')
temporary = root / 'generations' / ('.rollback-' + uuid4().hex)
try:
    temporary.symlink_to(target, target_is_directory=True)
    os.replace(temporary, root / 'current')
finally:
    temporary.unlink(missing_ok=True)
```

回退后启动前执行 `uv run python -m app.cli reset-password` 撤销旧代残留会话并设置密码。更换应用版本必须同时恢复兼容数据库，不假定 Alembic downgrade 能保留全部数据。确认新库长期正常并另有备份后，才手工清理明确不再使用的旧代。

## 系统页

登录后访问 `#/admin/system`，查看应用/数据库版本、动漫/场景/素材数量、媒体占用和最近成功备份，点击刷新获取最新值。页面提供修改密码，成功后所有设备需重新登录。网页没有备份恢复执行接口或按钮。
