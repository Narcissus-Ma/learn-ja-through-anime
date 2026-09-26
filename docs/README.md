# 文档索引

## 当前改造目标（局域网个人版）

- [PRD v2](PRD.md)：现有前端保留范围、登录、内容管理、FastAPI 架构、数据迁移、Docker 与验收标准。
- [执行计划](IMPLEMENTATION_PLAN.md)：代码基线、目标文件、阶段依赖、实施步骤、验证及运维命令约定。

T01–T12 全部完成，当前进度 **12/12**。已通过阅读与管理功能回归、50 动漫/2,000 场景性能测试、真实 Docker 备份恢复及 Mac → Ubuntu 局域网访问验收。目标主机为 Ubuntu `192.168.66.204`；测试容器已清理，正式数据切换尚未执行。

- [API 契约](api-contract.md)：健康检查和后续业务接口的字段、错误码及版本规则。
- [部署运行手册](deployment.md)：Docker 初始化、局域网配置、重建升级和故障处理。
- [备份与恢复](backup-restore.md)：离线维护命令、备份范围、恢复校验和指针回退。
- [验证报告](verification-report.md)：已执行任务的结果、截图基线和已知问题。

## 现有前端资料

- [UI 设计](UI.md)：现有阅读页面与组件参考；与 PRD v2 冲突时以新版 PRD 为准。
- [国际化与主题更新计划](i18n-theme-update-plan.md)。
- [国际化与主题维护指南](i18n-theme-guide.md)：现有四语言与主题行为需保留。

## 历史归档

- [静态版 PRD](archive/prd-static-v1.md)。
- [静态版实施计划](archive/implementation-plan-static-v1.md)。

历史文档中的“无后端、图床必选、GitHub Pages/Cloudflare Pages 部署”仅适用于原静态版本。
