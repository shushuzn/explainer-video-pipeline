# JSON 规格参考

`explain.py` 读一份 JSON，产出讲解页、封面、旁白与成片。本文列出全部字段。

## 顶层字段

| 字段 | 类型 | 说明 |
|---|---|---|
| `project` | string | **必填**。成片文件名（自动加 `.mp4`） |
| `output` | string | 覆盖成片文件名（含扩展名） |
| `source_note` | string | 每页页脚的出处说明 |
| `voice` | string | TTS 音色，默认 `zh-CN-YunyangNeural` |
| `rate` | string | 语速，默认 `-4%`（略慢，便于跟读） |
| `pad` | number | 每页旁白结束后的留白秒数，默认 `0.9` |
| `fade` | number | 成片首尾淡入淡出秒数，默认 `0.8` |
| `work_dir` | string | 中间产物目录名，默认 `build` |
| `font` | string | 指定中文字体名；不填则自动探测 |
| `theme` | object | 覆盖配色，键见下 |
| `cover` | object | 封面（字段同 `title` 布局） |
| `pages` | array | **必填**。页面数组 |

**配色键**（`theme` 可覆盖任意一项）：

| 键 | 默认值 | 用途 |
|---|---|---|
| `bg` | `#0A111E` | 背景 |
| `panel` | `#121B2D` | 面板填充 |
| `edge` | `#25324B` | 面板描边 |
| `fg` | `#E9EFF8` | 正文 |
| `sub` | `#93A5BF` | 次要文字 |
| `accent` | `#4FD1E0` | 强调（小标题、引导条） |
| `gold` | `#F2B84B` | 结论 / 高亮 |
| `glow` | `#7FE3F0` | 公式 |

## 页面通用字段

| 字段 | 说明 |
|---|---|
| `layout` | 布局名，见下表，默认 `bullets` |
| `index` | 页眉序号，如 `"02 — 三项式条件"` |
| `title` | 页眉标题 |
| `narration` | **每页必填**。旁白稿，写成口语读法 |
| `chart` / `chart_rect` / `chart_params` | 可选图表，见"图表库" |

## 布局一览

| `layout` | 用途 | 关键字段 |
|---|---|---|
| `title` | 封面 / 首页 | `kicker` `titles`(数组) `subtitle` `formula` `formula_size` `lines`(数组) `lines_size` `pills`(数组) `footnote` |
| `lead` | 核心命题页，左文右图 | `blocks:[{label, lines[], rule}]` `chart` |
| `columns` | 顶部公式 + N 张卡片 | `intro` `formula` `formula_note` `formula_size` `columns:[{formula,cond,name,desc,note}]` `cards_y` `cards_h` `note` `bottom_panel:{y,h,title,formula,note}` |
| `stack` | 纵向堆叠整幅面板 | `start_y` `panel_h` `panel_gap` `panels:[{y,h,title,lines[],math,math_x,math_size}]` `notes` `notes_y` |
| `grid2` | 2×2 分类矩阵 | `col_labels` `cells:[{name,cond,desc,hl}]` `notes` `notes_y` |
| `formula_note` | 主公式 + 并排说明块 | `formula` `formula_size` `blocks:[{title,lines[]}]` `blocks_y` `blocks_h` `notes` `notes_y` |
| `split_panel` | 左列表 + 右卡片面板 | `items_y` `items:[{k,v,gap}]` `right_panel:{x,y,w,h,title,items:[{f,d,gap}],note}` `notes` `notes_y` |
| `bullets` | 纯列表 / 结论页 | `items_y` `items:[{k,v,gap}]` `k_size` `v_size` `takeaway` `takeaway_y` `takeaway_h` `takeaway_size` |

带 `*_y` / `*_h` 的字段都是图宽/图高比例（0–1），用来微调版式，不填则用内置默认值。

## 图表库

| `chart` | 说明 | `chart_params` |
|---|---|---|
| `three_paths` | 三条样本路径纵向堆叠：吸收 / 瞬时反射 / 粘性反射 | `labels`(数组) `subs`(数组) |
| `boundary_paths` | 单幅边界示意图带图例（常用于封面右侧） | `note` |
| `scale_compare` | 双对数坐标两条幂律曲线比较 | `nu` `label_a` `label_b` |

`chart_rect` 覆盖位置：`[x, y, w, h]`，均为图宽/图高比例。

新增图表：在 `CHARTS` 字典注册 `fn(fig, rect, theme, params)`，无需改动主流程。

## 行内样式

`lines` / `notes` / `items` 里的元素支持**字符串**或**对象**：

```json
{"t": "文本", "size": 18, "hl": true, "strong": true, "math": true, "gap": 0.05}
```

| 键 | 效果 |
|---|---|
| `t` | 文本内容 |
| `size` | 字号 |
| `hl` | 金色强调 |
| `strong` | 亮色正文（区别于次要灰） |
| `math` | glow 色（公式专用色） |
| `gap` | 到下一项的间距（图高比例） |

## 排版硬约束

都是实际踩出来的，违反会出错或出丑：

1. **Unicode 数学字符必须写进 `$...$`**。`p₃` `f″` `∫` `∧` `∞` 这类字面量在 CJK 字体里没有字形，会触发 `Glyph ... missing` 并显示为方框。改写成 `$p_{3}$` `$f''$` `$\int$` `$\wedge$` `$\infty$`。
2. **多行文本逐行显式给 `y`**，不要靠 `linespacing` 推算——推算会系统性低估行高，导致文字压边框。
3. **文本块底边到面板下边缘至少留 0.03 图高**。
4. **`fig.text` 用 `va="top"` 时 `y` 是文字块顶边**，向下延伸约 `size × 1.4 / 1080 × 1.389` 图高。排标题与下方面板的间距要按这个算。
5. **`mathtext` 不支持 `\big` `\Big`**，用 `\left(` `\right)` 或普通括号。
6. **`\int_a^b` 带上下限时字形很高**，公式面板高度至少 0.15 图高、字号不超过 34。
7. **中文与公式拆成两个 text 对象**，避免中文字体与 `mathtext` 打架。
8. **底部信息拆成 3–4 个 pill 标签块**，别写成一行长句——字段一多必然越过中轴压到主视觉。
9. 渲染遇 `PermissionError`（PNG 被预览进程持有）→ 改 `work_dir` 换干净目录。

## 旁白稿写法

数学符号一律写成**口语读法**，直接给 TTS 塞 LaTeX 必然念错：

| 写法 | 读作 |
|---|---|
| `sign x` | x 的符号 |
| `t^{-ν}` | t 的负 nu 次方 |
| `\|x\|` | x 的绝对值 |
| `Itô` | 伊藤 |
| `p₁` | p 下标一 |
| `f'` / `f''` | f 一撇 / f 两撇 |

语速参考：中文约 **4.3 字/秒**（含标点停顿），用它估算时长、控制篇幅。

## 完整示例

- `examples/feller.json` —— Feller 边界条件，8 页，约 6 分钟
- `examples/krylov.json` —— 奇异漂移热方程，4 页，约 91 秒
