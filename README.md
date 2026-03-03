# Learn JA through Anime

一个纯静态站点：用「动漫 → 场景」组织截图与学习笔记，支持在 GitHub Pages / Cloudflare Pages 部署。

## 开始

1. 安装依赖：`pnpm install`
2. 本地开发：`pnpm dev`
3. 构建：`pnpm build`
4. 预览：`pnpm preview`

## 内容维护

- 索引：`public/data/index.json`
- 场景描述（Markdown）：`public/data/scenes/*.md`
- 图片：使用第三方图床/CDN URL（不要把图片放进仓库）

可选：配置 `VITE_IMAGE_BASE_URL` 以支持在 `index.json` 内写相对图片路径。

## 部署

- GitHub Pages（gh-pages CLI）：先 `pnpm add -D gh-pages`，再运行 `pnpm deploy`，并在仓库 Settings → Pages 里选择 `gh-pages` 分支发布
- Cloudflare Pages：构建命令 `pnpm install && pnpm build`，输出目录 `dist`
