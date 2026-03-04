# 国际化与主题维护指南

## 1. 功能概览

- 国际化语言：
  - `zh-CN`（简体中文）
  - `zh-TW`（繁体中文）
  - `en-US`（英语）
  - `ja-JP`（日语）
- 主题模式：
  - `light`（日间）
  - `dark`（夜间）

## 2. 代码结构

### 2.1 国际化目录

- `src/features/i18n/i18n.ts`：i18n 初始化
- `src/features/i18n/locale.ts`：语言类型、默认语言、归一化逻辑
- `src/features/i18n/use-app-locale.ts`：当前语言 Hook
- `src/features/i18n/locales/*/common.json`：多语言资源

### 2.2 主题目录

- `src/features/theme/theme-provider.tsx`：主题上下文与持久化
- `src/features/theme/use-theme.ts`：主题读取/切换 Hook

### 2.3 样式入口

- `src/assets/styles/global.less`：按主题定义 CSS 变量
- `src/assets/styles/variables.less`：Less 变量映射到 CSS 变量

## 3. 国际化说明

### 3.1 文案资源管理

- 公共文案统一在 `common.json` 中维护。
- 所有语言文件必须保持 key 一致，避免运行时缺失。

### 3.2 回退策略

- i18n 回退语言：`zh-CN`
- 数据字段回退顺序：
  1. 当前语言值
  2. `zh-CN`
  3. 第一个可用值

### 3.3 新增文案 key 流程

1. 在 `zh-CN/common.json` 新增 key。
2. 同步补齐 `zh-TW` / `en-US` / `ja-JP`。
3. 页面内用 `t('...')` 引用，不再写硬编码文本。

## 4. 内容数据结构

### 4.1 支持的多语言字段

- `anime.title`
- `anime.summary`
- `anime.tags`
- `scene.title`
- `scene.imageAlt`
- `scene.description`
- `scene.descriptionPathByLocale`
- `scene.tags`
- `scene.episode`

### 4.2 `descriptionPathByLocale` 示例

```json
{
  "descriptionPathByLocale": {
    "zh-CN": "data/scenes/demo-scene-01.zh-CN.md",
    "zh-TW": "data/scenes/demo-scene-01.zh-TW.md",
    "en-US": "data/scenes/demo-scene-01.en-US.md",
    "ja-JP": "data/scenes/demo-scene-01.ja-JP.md"
  }
}
```

### 4.3 新增场景建议

1. 先补 `zh-CN` 内容，确保兜底可用。
2. 再逐步补全其他语言 Markdown。
3. 每次改动后在四种语言下分别预览场景详情页。

## 5. 主题说明

### 5.1 主题来源优先级

1. 用户手动选择（`localStorage['app.theme']`）
2. 系统偏好（`prefers-color-scheme`）
3. 默认值（`light`）

### 5.2 主题与 Ant Design 联动

- `light` 使用 `defaultAlgorithm`
- `dark` 使用 `darkAlgorithm`
- 同时通过 `ConfigProvider` 注入基础 token

### 5.3 新增主题变量建议

1. 在 `global.less` 的 light/dark 块中新增 `--xxx` 变量。
2. 在 `variables.less` 增加对应 Less 映射变量。
3. 页面样式仅使用 Less 变量，避免直接写固定色值。

## 6. 本地验证清单

1. 运行 `pnpm dev`。
2. 在 Header 切换 4 种语言，确认页面文案和内容同步切换。
3. 在 Header 切换 light/dark，确认全局背景、卡片、文本对比度正常。
4. 刷新页面，确认语言与主题保持不变。
5. 运行 `pnpm build`，确保构建通过。

## 7. 常见问题

### 7.1 切换语言后内容没变化

- 检查 `index.json` 对应字段是否为多语言结构。
- 检查目标语言 key 是否存在。

### 7.2 深色模式下颜色不一致

- 检查样式是否仍有硬编码 `rgba` / `#hex`。
- 优先改为变量：`@ink`、`@card`、`@cardBorder` 等。

### 7.3 场景描述为空

- 检查 `descriptionPathByLocale` 文件路径是否存在。
- 缺失语言时会回退到 `zh-CN`，若 `zh-CN` 也缺失则显示空态。
