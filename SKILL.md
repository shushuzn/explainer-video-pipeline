---
name: explainer-video-pipeline
description: 用本机工具链生产讲解视频（知识讲解、论文解读、课件视频）——数据驱动的通用脚本 explain.py：读一份 JSON 内容规格，渲染讲解页 + 封面 + 中文神经语音旁白 + ffmpeg 合成成片。当用户要「讲解视频 / 解读视频 / 课件视频」且要求公式准确、旁白可控、多页分章节时使用。不用于纯氛围性/片头类 AI 视频（那走 miora 视频生成）。
agent_created: true
---

# 讲解视频生产链路（数据驱动）

> 开源仓库（脚本与文档的源头）：https://github.com/shushuzn/explainer-video-pipeline
> 本地技能目录 `~/.workbuddy/skills/explainer-video-pipeline/` 与仓库保持同步；改动先落仓库再回同步。

## 何时用 / 何时不用

- **用**：交付物是「把一件事讲清楚」的视频，需要公式准确、旁白可控、分页推进。
- **不用**：只要氛围画面 / 片头动画 → 走 miora 视频生成；只要分镜稿不要成片 → 只做讲解页。

**关键判断（踩过的坑）**：AI 文生视频**做不了**讲解视频——单次生成约 5 秒单镜、音轨是模型一次性生成的氛围音（不可脚本化）、画面里的文字与公式不可控。用户说"讲解视频"时**不要**用 miora 视频工具，直接用本链路，并且先把这一点如实告诉他。

## 一句话流程

**写 JSON 规格 → 跑 `explain.py` → 交付。** 换选题只改 JSON，不碰代码。

```bash
python ~/.workbuddy/skills/explainer-video-pipeline/templates/explain.py spec.json
#   --only check    只校验规格，不产出文件
#   --only render   只渲染页面+封面（快速迭代版式）
#   --only voice    只合成旁白
#   --only build    用已有旁白合成成片
```

脚本自带三层保护，出错时会直接给出可执行的补救命令，不用猜：

- **`--only check`**：校验布局名、图表名、每页 `narration` 是否缺失，errors 阻断、warnings 提示。
- **依赖预检**：缺 `ffmpeg` / `ffprobe` / `edge-tts` 时打印对应平台的安装命令后退出，不抛原始异常。
- **中文字体自动探测**：按 `Microsoft YaHei → PingFang SC → Hiragino Sans GB → Noto Sans CJK SC → …` 顺序选，可用 spec 的 `font` 字段指定；选用结果会打印出来。

- 依赖：Python 托管 venv `C:\Users\35234\.workbuddy\binaries\python\envs\default`（`matplotlib` + `edge-tts` + `Pillow`）；`ffmpeg` / `ffprobe` 在 PATH 上。
- **离线 SAPI TTS 不可用**（`Add-Type` 与 `New-Object -ComObject` 被安全策略拦截），不要再试。
- **该环境 Git Bash 极简**：`rm` / `grep` / `head` / `tail` / `ls` 都不存在。删文件用 PowerShell `Remove-Item`，文本过滤在 Python 里做。
- **git 推送要走环境变量里的代理**：全局 `http.proxy` 是 `http://127.0.0.1:7897`（Clash），未运行时 push 报 `Failed to connect over proxy`。先测端口，再用可用的那个覆盖：`git -c http.proxy=http://127.0.0.1:56082 -c https.proxy=http://127.0.0.1:56082 push`。不要改全局配置。
- `gh` 不在 bash 的默认 PATH 里，完整路径 `/c/Program Files/GitHub CLI/gh`；`gh auth status` 可确认登录态。
- 输出落在 spec 所在目录：`build/frames/pageN.png`、`build/audio/pageN.mp3`、`build/cover.png`、`build/segments/`、`<project>.mp4`。

## 规格文件（JSON）

顶层：

| 字段 | 说明 |
|---|---|
| `project` | 成片文件名（自动加 `.mp4`），可用 `output` 覆盖 |
| `source_note` | 页脚出处说明 |
| `voice` / `rate` | 默认 `zh-CN-YunyangNeural` / `-4%` |
| `pad` / `fade` | 每页旁白后留白 0.9s；首尾淡入淡出 0.8s |
| `theme` | 覆盖配色键：`bg panel edge fg sub accent gold glow` |
| `cover` | 封面（见下） |
| `pages` | 页面数组，每页 `layout` + `narration` + 该布局字段 |

封面 `cover`：`kicker` / `titles`(数组) / `subtitle` / `formula` / `lines`(数组) / `pills`(数组) / `chart` / `chart_params`。

每页 `pages[i]` 通用字段：`layout`、`index`（如 `"02 — 三项式条件"`）、`title`、`narration`。

### 布局一览

| `layout` | 用途 | 关键字段 |
|---|---|---|
| `title` | 封面/首页 | `kicker` `titles` `subtitle` `formula` `lines` `pills` `footnote` |
| `lead` | 核心命题页，左文右图 | `blocks:[{label, lines[], rule}]` `chart` |
| `columns` | 顶部公式 + N 张卡片 | `formula` `formula_note` `columns:[{formula,cond,name,desc,note}]` `note` `intro` `bottom_panel` |
| `stack` | 纵向堆叠整幅面板 | `panels:[{title,lines[],math}]` `notes` |
| `grid2` | 2×2 分类矩阵 | `col_labels` `cells:[{name,cond,desc,hl}]` `notes` |
| `formula_note` | 主公式 + 并排说明块 | `formula` `blocks:[{title,lines[]}]` `notes` |
| `split_panel` | 左列表 + 右卡片面板 | `items:[{k,v}]` `right_panel` `notes` |
| `bullets` | 纯列表 / 结论页 | `items:[{k,v}]` `takeaway` |

### 图表库（可选，填 `chart`）

- `three_paths` —— 三条样本路径：吸收 / 瞬时反射 / 粘性反射，纵向堆叠（`lead` 页右侧）
- `boundary_paths` —— 单幅边界示意图带图例（封面右侧）
- `scale_compare` —— 双对数坐标两条幂律曲线比较（`chart_params.nu`）

`chart_rect` 可覆盖位置 `[x, y, w, h]`（图宽比例）。新增图表类型：在 `CHARTS` 字典注册 `fn(fig, rect, theme, params)`。

### 行内样式

列表项（`lines` / `notes` / `items`）支持字符串或对象：
`{"t": "文本", "size": 18, "hl": true, "strong": true, "math": true, "gap": 0.05}`
- `hl` → 金色强调；`strong` → 亮色正文；`math` → glow 色；`gap` → 到下一项的间距。

完整可运行示例（两份，覆盖了不同的布局组合）：
- `templates/example.json` —— Feller 边界条件，8 页，成片 356 秒
- `templates/example-krylov.json` —— 奇异漂移热方程的内点不连续解，4 页，成片 91 秒

## 排版硬约束（都是实际踩出来的）

- **Unicode 下标与数学符号必须写进 `$...$`**（`$p_{3}>0$`、`$f''$`、`$\int$`、`$\wedge$`、`$\infty$`）。直接写字面量 `p₃` `f″` `∫` `∧` `∞` 会触发 `Glyph 8323 missing` 并显示为方框——中文字体里没这些字形。`render` 后**必须检查 stderr 有无 Glyph 警告**。
- **多行文本逐行显式给 y**，不要靠 `linespacing` 推算——推算会系统性低估行高，导致压边框。
- 文本块底边到圆角面板下边缘**至少留 0.03 图高**。
- `mathtext` **不支持** `\big` `\Big`；用 `\left(` `\right)` 或普通括号。
- `\int_a^b` 带上下限时字形很高 → 公式面板高度 ≥0.15 图高、字号 ≤34。
- 中文字体 `Microsoft YaHei` + `mathtext.fontset='cm'` 不冲突（**中文与公式拆成两个 text 对象**）。
- **`fig.text` 用 `va="top"` 时 `y` 是文字块顶边**，往下延伸约 `size×1.4/1080×1.389` 图高。
- 底部信息拆成 3–4 个圆角标签块（pill），别写成一行长句——字段一多必然越过中轴压到主视觉。pill 宽度按 `CJK字数×字号 / 1920` 估，渲染后**必须看图校一次**是否越界。
- 渲染遇 `PermissionError: [Errno 13]`（PNG 被旧进程/预览持有）→ 改 `work_dir` 换干净目录，不要死磕解锁。

## 旁白稿

数学符号一律写成**口语读法**，直接给 TTS 塞 LaTeX 必然念错。
`sign x` → "x 的符号"；`t^{-ν}` → "t 的负 nu 次方"；`Itô` → "伊藤"；`|x|` → "x 的绝对值"；下标 `p₁` → "p 下标一"；`f'` → "f 一撇"、`f''` → "f 两撇"。
语速参考：中文约 **4.3 字/秒**（含标点停顿），用它估时长、控篇幅。

## 验收

1. `ffprobe` 读实际规格（分辨率 / fps / 时长 / 音轨）。
2. 抽帧拼 contact sheet 目视确认页序与内容。
3. **若当前模型读不了图片（Read 返回"内容已被过滤"），就不要声称做了目视验收**——只报程序化核验结果（尺寸、Glyph 告警、时长、响度），并如实告诉用户视觉部分需要他本人或切换多模态模型确认。**编造"我看过了/没问题"是严重失信。**

## 交付

- 成片落在**项目根目录**，不要放进 `.workbuddy/`。
- 封面图与成片写进**同一张** `.miora` 画布：`miora_write_canvas` → `miora_open_canvas` → `present_files`（**画布路径在前**，`copied_assets` 在后）。讲解页原图可一并给出，能当课件页单独用。
- **不要断言**"画面流畅""旁白自然""运镜到位"这类无从核验的事；只报可核验的规格（时长、分辨率、响度、页序）。
