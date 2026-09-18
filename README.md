# Learn JA through Anime

当前代码是纯静态站点：用「动漫 → 场景」组织截图与学习笔记，支持在 GitHub Pages / Cloudflare Pages 部署。

正在规划局域网个人版：保留现有阅读界面，增加单账号登录、内容管理、FastAPI 后端与 Docker 部署。新版需求见 [PRD](docs/PRD.md)，执行步骤见 [实施计划](docs/IMPLEMENTATION_PLAN.md)。以下运行与内容维护说明仍适用于当前静态实现；后端尚未实现。

## 开始

1. 安装依赖：`pnpm install`
2. 本地开发：`pnpm dev`
3. 构建：`pnpm build`
4. 预览：`pnpm preview`

## 国际化与主题

- 国际化语言：`zh-CN`、`zh-TW`、`en-US`、`ja-JP`
- 主题模式：`light`、`dark`
- 使用方式：在顶部 Header 中直接切换语言和主题
- 持久化：
  - 语言保存在 `localStorage['app.locale']`
  - 主题保存在 `localStorage['app.theme']`
- 回退策略：
  - 语言回退：当前语言缺失时回退到 `zh-CN`
  - 数据回退：多语言字段缺失时优先取 `zh-CN`，仍缺失时取首个可用值

## 内容维护

- 索引：`public/data/index.json`
- 场景描述（Markdown）：`public/data/scenes/*.md`
- 图片：使用第三方图床/CDN URL（不要把图片放进仓库）

可选：配置 `VITE_IMAGE_BASE_URL` 以支持在 `index.json` 内写相对图片路径。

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

### 新增一个多语言场景（推荐流程）

1. 在 `public/data/scenes/` 新建多语言 Markdown 文件（例如 `demo-scene-03.zh-CN.md`、`demo-scene-03.en-US.md`）。
2. 在 `public/data/index.json` 的 `scenes` 中新增场景，并填写 `descriptionPathByLocale`。
3. 若某些语言暂时缺失，可先不填，系统会自动回退到 `zh-CN`。
4. 本地验证：`pnpm dev` 后切换语言检查展示是否符合预期。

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

- GitHub Pages（gh-pages CLI）：先 `pnpm add -D gh-pages`，再运行 `pnpm deploy`，并在仓库 Settings → Pages 里选择 `gh-pages` 分支发布
- Cloudflare Pages：构建命令 `pnpm install && pnpm build`，输出目录 `dist`
