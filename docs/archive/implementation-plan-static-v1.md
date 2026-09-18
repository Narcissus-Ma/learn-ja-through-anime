# 实施计划（工程落地 + 里程碑）

## 0. 关键决策（先定死，避免返工）
1. **数据来源**：纯静态文件（`public/data`），通过 `fetch()` 读取；不引入后端/数据库。
2. **图片来源**：所有图片使用第三方图床/CDN 的 URL 引入（不把图片放进仓库，不使用 `public/assets` 托管图片）。
3. **描述格式**：推荐 Markdown（`.md` 文件），以便排版与后续扩展。
4. **路由**：`react-router-dom` 的 `HashRouter`（满足 GitHub Pages/Cloudflare Pages 刷新不 404）。
5. **样式**：Ant Design（组件）+ 自己的 `Less`（站点布局与少量覆盖）；Antd 主题建议用 `ConfigProvider` tokens。

## 1. 目标产物（Definition of Done）
- 能在本地 `pnpm dev` 运行，浏览 3 个核心页面：首页/动漫详情/场景详情。
- 能在 GitHub Pages 与 Cloudflare Pages 同时部署并可用。
- 内容可通过“增量维护静态文件”的方式持续增长（图床 URL + markdown + index.json）。

## 2. 推荐目录结构（MVP）
```
.
├─ public/
│  ├─ data/
│  │  ├─ index.json
│  │  └─ scenes/
│  │     └─ <sceneId>.md
├─ src/
│  ├─ assets/
│  │  └─ styles/
│  │     ├─ variables.less
│  │     └─ global.less
│  ├─ components/
│  │  ├─ atoms/
│  │  ├─ molecules/
│  │  │  ├─ anime-card/
│  │  │  │  ├─ anime-card.tsx
│  │  │  │  └─ index.ts
│  │  │  ├─ scene-card/
│  │  │  │  ├─ scene-card.tsx
│  │  │  │  └─ index.ts
│  │  │  └─ scene-navigator/
│  │  │     ├─ scene-navigator.tsx
│  │  │     └─ index.ts
│  │  ├─ organisms/
│  │  │  └─ app-header/
│  │  │     ├─ app-header.tsx
│  │  │     └─ index.ts
│  │  └─ index.ts
│  ├─ features/
│  │  └─ library/
│  │     ├─ hooks/
│  │     │  ├─ use-anime-list.ts
│  │     │  └─ use-scene.ts
│  │     ├─ services/
│  │     │  └─ content.service.ts
│  │     ├─ types.ts
│  │     └─ index.ts
│  ├─ hooks/
│  ├─ layouts/
│  │  └─ app-layout.tsx
│  ├─ pages/
│  │  ├─ home-page/
│  │  │  ├─ home-page.tsx
│  │  │  └─ index.ts
│  │  ├─ anime-page/
│  │  │  ├─ anime-page.tsx
│  │  │  └─ index.ts
│  │  ├─ scene-page/
│  │  │  ├─ scene-page.tsx
│  │  │  └─ index.ts
│  │  └─ search-page/ (可选)
│  ├─ router/
│  │  └─ index.tsx
│  ├─ services/
│  ├─ types/
│  ├─ utils/
│  ├─ App.tsx
│  └─ main.tsx
└─ docs/
```

说明（对齐 `react-file-structure` skill）：
- 文件/目录统一使用 **kebab-case**，避免跨平台大小写问题。
- 页面：放在 `pages/<page-name>/` 内，页面内文件就近（colocation）。
- 业务域：静态内容读取与解析优先收敛到 `features/library/*`，页面仅做组合与交互。
- 共享 UI：放在 `components/`，按 atoms/molecules/organisms 粗粒度分层，避免业务逻辑反向依赖到共享组件。

## 3. 里程碑拆解（按最小可运行路径推进）

### M1：工程初始化 + 基础骨架（0.5~1 天）
交付：
- Vite + React + TS 项目初始化（pnpm）。
- 引入 Ant Design、Less、React Router（HashRouter）。
- `layouts/app-layout.tsx`（Header/Content/Footer）与 `router/index.tsx` 路由占位。
- `pages/home-page`、`pages/anime-page`、`pages/scene-page` 页面占位。

验收：
- `#/`、`#/anime/:animeId`、`#/scene/:sceneId` 3 个路由可访问且页面不报错。

### M2：数据模型 + 内容读取（0.5~1 天）
交付：
- 定义 `Anime` / `Scene` TS 类型（建议先放 `features/library/types.ts`；若后续跨域复用再提升到 `src/types/`）。
  - `Scene` 至少包含 `imageUrl`（可选 `thumbUrl`/`imageAlt`），用于第三方图床图片展示。
  - 如需便捷切换图床域名：支持 `VITE_IMAGE_BASE_URL`（`imageUrl` 可写相对路径，运行时拼接成完整 URL）。
- 实现 `features/library/services/content.service.ts`：
  - 通过 `import.meta.env.BASE_URL` 拼接静态资源路径（适配 `base: './'`）：例如 `fetch(\`\${import.meta.env.BASE_URL}data/index.json\`)`
  - 读取 Markdown 描述：`fetch(\`\${import.meta.env.BASE_URL}\${descriptionPath}\`)`（或直接使用 `description`）
- 实现加载场景描述：
  - 若 `descriptionPath`：使用 `BASE_URL` 拼接后 `fetch()` 读取 Markdown 文本
  - 若 `description`：直接渲染
- 加入错误态/空态组件（加载中、加载失败、无数据）。

验收：
- 在 `public/data/index.json` 填入 1 部动漫 + 2 个场景，能正确渲染列表与详情。

### M3：核心 UI 完成（1~2 天）
交付：
- 首页动漫网格（搜索过滤）。
- 动漫详情页场景列表（关键词过滤 + 标签过滤可选）。
- 场景详情页：
  - 图片预览（Antd `Image`）
  - 描述正文（`Typography`；若启用 Markdown 则用 `react-markdown`）
  - 上一/下一导航（基于 `order` 或数组顺序）

验收：
- 能从首页一路点进场景详情，并通过上一/下一连续浏览。

### M4：搜索与体验打磨（可选，0.5~1 天）
交付：
- 全站搜索页（`#/search?q=`）或 Header 内联搜索跳转。
- 结果卡片高亮（可选）。
- 响应式优化：移动端详情页纵向排布。

验收：
- 输入关键词可命中场景描述并跳转到对应详情。

### M5：部署打通（0.5 天）
GitHub Pages：
- 使用 `gh-pages` CLI 发布到 `gh-pages` 分支（本地执行）。
- 依赖安装：`pnpm add -D gh-pages`
- 发布命令：`pnpm deploy`（会先 `pnpm build` 再把 `dist` 推到 `gh-pages` 分支）
- 仓库设置：GitHub → Settings → Pages → Source 选择 `Deploy from a branch`，Branch 选 `gh-pages` / `/(root)`
- 确保 `base` 与资源路径在 Pages 下可用（本项目已在 `vite.config.ts` 里设置 `base: './'`）。

Cloudflare Pages：
- 构建命令：推荐先提交 `pnpm-lock.yaml` 后使用 `pnpm install --frozen-lockfile && pnpm build`；若未提交 lockfile，则用 `pnpm install && pnpm build`
- 输出目录：`dist`

验收：
- 两个平台的 URL 均可打开首页，并能通过路由访问到场景详情（hash 刷新不丢失）。

## 4. 内容录入工作流（无后端的现实做法）
### 4.1 新增一条场景（推荐流程）
1. 准备截图：转成 `webp`（体积更小），上传到第三方图床/CDN，得到可公开访问的 `imageUrl`（可选再提供 `thumbUrl`）。
2. 写描述：新建 `public/data/scenes/<sceneId>.md`
3. 更新索引：在 `public/data/index.json` 增加/更新对应 `Scene` 条目（写入 `imageUrl`/`thumbUrl`，或写入相对路径并由前端拼接图床基地址）
4. 本地预览：`pnpm dev` 检查显示与路径
5. 提交并推送：触发自动部署

### 4.2 质量要求（建议）
- `sceneId` 与文件名一致，避免路径错乱。
- 图片宽度建议 ≥ 1280px；体积尽量 < 500KB（个人站点体验更好）；优先使用支持缓存/压缩/裁剪的 CDN。
- `imageUrl` 建议使用稳定的永久链接（避免带临时 token 的 URL），并尽量保持命名/目录结构可预测（如 `<animeId>/<sceneId>.webp`）。
- 描述正文建议结构化（例如：原句/拆解/语法点/生词/复习点），便于检索与复习。

## 5. 风险与对策
- 静态站点“在线编辑”难：MVP 先走文件维护；未来可加“本地草稿 + 导出 JSON/MD”。
- 数据量变大后搜索性能：先用前端内存过滤；若场景过千，可做简单倒排索引（构建期生成 JSON）。
- 图片体积与加载：统一 `webp` + 列表懒加载；必要时提供 `thumbUrl`（后续增强）。
- 图床稳定性与跨域：选择稳定的图床/CDN；前端加 `onError` 回退占位图，并在必要时通过环境变量切换图床域名。
