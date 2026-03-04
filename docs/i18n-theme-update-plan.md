# 国际化与主题切换功能更新计划

## 1. 背景与目标

- 项目技术栈：React + TypeScript + Vite + Ant Design + Less Modules。
- 新增功能范围：
  - 国际化：简体中文（`zh-CN`）、繁体中文（`zh-TW`）、英语（`en-US`）、日语（`ja-JP`）。
  - 主题切换：日间模式（`light`）与夜间模式（`dark`）。
- 目标：
  - 语言和主题可实时切换。
  - 刷新后保留用户选择（持久化）。
  - 保持现有页面结构和路由行为不变。

## 2. 功能更新计划（里程碑）

### M0 范围确认与设计基线（0.5 天）

- 统一语言编码、主题枚举、回退策略。
- 确认国际化覆盖范围：全局 UI 文案 + 内容数据字段。
- 确认主题覆盖范围：Antd Token + 站点自定义 Less 样式。

**验收标准**
- 形成统一命名规范与回退规则文档，避免后续返工。

### M1 国际化基础设施（1 天）

- 引入 `i18next`、`react-i18next`、`i18next-browser-languagedetector`。
- 新建 `src/features/i18n/` 模块并初始化 i18n。
- 建立 4 套基础文案资源文件（`common.json`）。
- 在入口挂载 i18n，并设置默认语言与回退语言（`zh-CN`）。
- 让 Antd `ConfigProvider` 跟随当前语言切换 locale。

**验收标准**
- 顶部、页脚、搜索等全局文案可切换四种语言。
- Antd 组件本地化文本可随语言变化。

### M2 内容国际化（1~1.5 天）

- 扩展 `public/data/index.json` 的内容字段为多语言结构。
- 场景描述支持按语言读取（如 `descriptionPathByLocale`）。
- 对缺失翻译内容执行回退：当前语言 -> `zh-CN`。

**验收标准**
- 列表页、详情页业务内容在四种语言下可展示。
- 任意语言缺失翻译时页面不报错、体验可用。

### M3 主题系统（1 天）

- 新建 `src/features/theme/`：`theme-provider.tsx` + `use-theme.ts`。
- 主题来源优先级：用户设置 > 系统偏好 > 默认值。
- 接入 Antd 主题算法：`defaultAlgorithm` / `darkAlgorithm`。
- 全局 Less 改为 CSS 变量驱动，实现自定义样式同步切换。

**验收标准**
- `light/dark` 一键切换，Antd 与自定义样式一致变化。
- 刷新后主题状态保持一致。

### M4 交互入口与体验增强（0.5 天）

- 在 Header 增加语言选择器与主题切换按钮。
- 切换时保持当前路由和查询参数不丢失（例如 `/search?q=...`）。
- 设置 `document.documentElement.lang` 与 `color-scheme`。

**验收标准**
- 用户可在任意页面直接切换语言与主题，不影响当前浏览上下文。

### M5 质量保障与文档收口（0.5~1 天）

- 自测矩阵：`4 语言 x 2 主题 x 核心页面`。
- 执行 `ESLint` / `Prettier` / `build` 检查。
- 更新 README 与字段迁移说明。

**验收标准**
- 代码质量检查通过，文档可指导后续维护和扩展。

## 3. 可执行任务清单

## 3.1 执行顺序

1. `T01-T06`：国际化基础设施。
2. `T07-T11`：主题切换基础设施。
3. `T12-T16`：业务内容国际化改造。
4. `T17-T20`：联调、自测、质量与文档。

## 3.2 任务明细

### T01 安装依赖并补充脚本

- 内容：
  - 安装 i18n 相关依赖。
  - 在 `package.json` 增加 `lint`、`format` 脚本（如缺失）。
- 涉及文件：`package.json`
- 建议命令：`pnpm add i18next react-i18next i18next-browser-languagedetector`
- 验收：依赖安装成功，脚本可执行。

### T02 建立 i18n 模块骨架

- 内容：
  - 新建 `src/features/i18n/i18n.ts`、`src/features/i18n/index.ts`。
  - 完成 i18n 初始化、语言检测、回退语言配置。
- 涉及文件：
  - `src/features/i18n/i18n.ts`
  - `src/features/i18n/index.ts`
- 验收：应用可启动，无 i18n 初始化错误。

### T03 创建 4 套语言资源文件

- 内容：创建 `zh-CN`、`zh-TW`、`en-US`、`ja-JP` 的 `common.json`，并保证 key 一致。
- 涉及文件：
  - `src/features/i18n/locales/zh-CN/common.json`
  - `src/features/i18n/locales/zh-TW/common.json`
  - `src/features/i18n/locales/en-US/common.json`
  - `src/features/i18n/locales/ja-JP/common.json`
- 验收：资源完整、键集合一致。

### T04 在入口挂载 i18n

- 内容：在 `main.tsx` 导入并初始化 i18n。
- 涉及文件：`src/main.tsx`
- 验收：`t()` 可取值，页面渲染正常。

### T05 接入 Antd locale 语言映射

- 内容：基于当前语言映射 `zh_CN`、`zh_TW`、`en_US`、`ja_JP` 到 `ConfigProvider`。
- 涉及文件：`src/App.tsx`
- 验收：Antd 内置文案可切换。

### T06 Header 增加语言切换并持久化

- 内容：在顶部新增语言选择器，语言写入 `localStorage` 并回显。
- 涉及文件：`src/components/organisms/app-header/app-header.tsx`
- 验收：刷新后语言保持；切换不丢路由状态。

### T07 创建主题 Provider 与 Hook

- 内容：
  - 新建 `src/features/theme/theme-provider.tsx`、`src/features/theme/use-theme.ts`。
  - 提供主题状态、切换方法、持久化逻辑。
- 涉及文件：
  - `src/features/theme/theme-provider.tsx`
  - `src/features/theme/use-theme.ts`
- 验收：组件可读取和切换主题状态。

### T08 在根组件接入主题 Provider

- 内容：在 `App.tsx` 包裹主题上下文并向下传递。
- 涉及文件：`src/App.tsx`
- 验收：全站可访问主题上下文。

### T09 联动 Antd 主题算法

- 内容：根据主题选择 `defaultAlgorithm` 或 `darkAlgorithm`。
- 涉及文件：`src/App.tsx`
- 验收：Antd 主题可随切换即时变化。

### T10 将全局样式改为 CSS 变量驱动

- 内容：
  - 在 `variables.less` 定义可切换变量。
  - 在 `global.less` 基于 `html[data-theme]` 注入 light/dark 变量值。
- 涉及文件：
  - `src/assets/styles/variables.less`
  - `src/assets/styles/global.less`
- 验收：自定义样式在 light/dark 下视觉一致且可读。

### T11 Header 增加主题切换按钮

- 内容：在顶部新增主题切换控件与无障碍标签。
- 涉及文件：
  - `src/components/organisms/app-header/app-header.tsx`
  - `src/components/organisms/app-header/app-header.module.less`
- 验收：点击后实时切换，刷新保持。

### T12 扩展业务类型为多语言结构

- 内容：在 `types.ts` 中用 `interface` 定义多语言字段结构，避免 `any`。
- 涉及文件：`src/features/library/types.ts`
- 验收：TS 类型检查通过，覆盖多语言场景。

### T13 改造内容数据结构

- 内容：更新 `public/data/index.json`，支持多语言标题/简介/标签/描述路径字段。
- 涉及文件：`public/data/index.json`
- 验收：内容数据可被新服务层解析。

### T14 改造内容服务并实现回退策略

- 内容：服务层按当前语言读取内容，缺失时回退到 `zh-CN`。
- 涉及文件：`src/features/library/services/content.service.ts`
- 验收：缺失翻译不崩溃、可正常展示回退内容。

### T15 页面与组件文案替换为 i18n key

- 内容：把硬编码 UI 文案替换为 `t('...')`。
- 涉及文件：
  - `src/layouts/app-layout.tsx`
  - `src/pages/home-page/home-page.tsx`
  - `src/pages/anime-page/anime-page.tsx`
  - `src/pages/scene-page/scene-page.tsx`
  - `src/pages/search-page/search-page.tsx`
- 验收：UI 文案可完全切换语言。

### T16 场景 Markdown 描述按语言加载

- 内容：实现 `descriptionPathByLocale` 的多语言正文读取。
- 涉及文件：`src/features/library/services/content.service.ts`
- 验收：详情页正文随语言切换。

### T17 执行联调自测矩阵

- 内容：对 `4 语言 x 2 主题 x 3 核心页面` 做功能回归。
- 涉及范围：首页、动漫页、场景页、搜索流程、上一/下一导航。
- 验收：主流程无阻断问题。

### T18 可访问性与视觉校验

- 内容：检查暗色模式对比度、移动端适配、按钮 `aria-label`。
- 验收：移动端无溢出，关键交互可访问。

### T19 质量检查与构建验证

- 内容：执行 `pnpm lint`、`pnpm format --check`、`pnpm build`。
- 验收：全部命令通过。

### T20 文档更新与迁移说明

- 内容：
  - 更新 README 中国际化与主题章节。
  - 补充数据字段示例、回退策略与扩展指南。
- 涉及文件：
  - `README.md`
  - `docs/TODOS.MD`
- 验收：新人可根据文档完成后续维护。

## 4. 工期建议

1. 第 1 天：`T01-T06`
2. 第 2 天：`T07-T11`
3. 第 3~4 天：`T12-T16`
4. 第 5 天：`T17-T20`

## 5. 风险与应对

- 翻译不完整：
  - 应对：统一回退到 `zh-CN`，并在开发环境打印缺失 key 提示。
- 深色主题视觉不一致：
  - 应对：使用 CSS 变量统一驱动，减少硬编码色值。
- 内容结构迁移影响旧数据：
  - 应对：服务层兼容旧字段过渡，逐步迁移数据文件。
