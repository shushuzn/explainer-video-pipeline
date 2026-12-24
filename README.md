# explainer-video-pipeline

纯代码讲解视频制作流水线：`script.json` 写清旁白、字幕、节拍与场景版式 → edge-tts 女声合成旁白与词边界 → 暖纸面 SVG 动画按节拍分段揭示 → 混音按 CodeAudio 格式（`<cosine>` + `<band>`）编码进 SVG → SVG 内嵌解码器还原 PCM → 逐帧渲染并合成 MP4，同时导出字幕与 PNG 封面。

仓库自带的 `script.json` 只是一份**纯模板占位脚本**（顶层 `"placeholder": true`，15 个场景，覆盖全部 15 种版式，全部是“占位”文案），不含任何具体视频内容；所有画面由通用版式渲染器按 `layout.type`、`layout.motif` 与 `activity.theme` 生成，按内容选择不同构图、配色与封面主视觉，换主题只需替换 `script.json`，不必改工具代码。

> **占位符门禁**：模板使用 `placeholder: true`；生产脚本必须**显式**写入 `"placeholder": false`（缺省、非布尔或为真值都阻断）。只要脚本仍有该标记或出现 `{{变量}}`、`占位`、`待填/TODO/TBD`、`替换为你的内容`、`示例标题/文案` 等文案，`verify / render / mp4 / covers / meta / all` 会直接 `blocked`（退出码 2），`status` 显示 `BLOCKED`，禁止宣称视频制作完成。

## 快速开始

```bash
pip install -r requirements.txt
python3 tools/pipeline.py doctor      # 环境自检
python3 tools/pipeline.py all         # audio -> tracks -> svg -> verify -> render -> mp4 -> covers -> meta
python3 tools/pipeline.py preview     # 每场景 3 帧预览图 -> build/preview/
python3 tools/pipeline.py status      # 产物新鲜度、占位符门禁与上次各阶段耗时
```

已完成阶段根据**内容哈希清单**自动跳过（`build/manifest.json`，不再看 mtime），并且只哈希与本阶段相关的 `script.json` 投影：改 `activity.intro` 不会让 audio/svg/covers/mp4 失效，改封面配置不会让 audio 失效，改标题会精准失效 svg/covers/mp4；`--force` 忽略缓存；显式运行 `verify` / `covers` 会强制执行。渲染并行度受 `min(CPU 核数, 4, 可用内存 / 1200MB)` 约束（同时读取 `/proc/meminfo` 与 cgroup v2/v1 配额）并输出进度/ETA；`--only-scenes 2,3` 只渲指定场景；`--with-voice-test` 额外生成语音测试页并跑 full 级校验。各阶段耗时写入 `build/stage_report.json`。

### 常用快捷命令

```bash
python3 tools/pipeline.py sample --scene 1        # 秒级试音：TTS -> CodeAudio -> SVG 解码 -> WAV
python3 tools/pipeline.py sample --scene 1 --mix  # 听成片混音：旁白+配乐+音效+响度归一
python3 tools/pipeline.py verify --level static   # 秒级静态校验
python3 tools/pipeline.py verify                  # 静态 + 主 SVG DOM + 解码 + SNR 门禁
python3 tools/pipeline.py verify --level full     # 再加语音测试页播放/暂停/重播
```

## 阶段一览

| 阶段 | 作用 | 产出 |
| --- | --- | --- |
| `audio` | 女声 TTS（`zh-CN-XiaoxiaoNeural`，并发+缓存）+ 词边界 + 原创配乐/音效 + BS.1770 响度归一 + 字幕 | `build/timeline.json`、`build/mix.wav`、`output/subtitles.srt` |
| `tracks` | 把混音按场景数编码为 CodeAudio 轨道（24 kHz、hop 384、top-288、qmax 255） | `build/tracks/track_*.xml`、`index.json` |
| `svg` | 按亮色主题与 `layout.type` 生成自包含动画 SVG（15 种版式 + 6 种主视觉 + 5 套亮色主题） | 主 SVG（`src/<slug>.svg`）、可选 `src/voice_test.svg` |
| `verify` | 占位符门禁 + schema 结构/语义校验 + 静态 / Chromium DOM / 分段揭示 / 文本越界与重叠 / 解码 / SNR ≥ 42 dB | `build/svg_audio.wav` |
| `render` | 无损 PNG 逐帧截图（断点续渲、`.stamp.json` 判定失效；并发按内存上限收敛） | `build/frames/frame_%05d.png` |
| `mp4` | 占位符门禁 → PNG 帧 + SVG 解码音轨 → x264 crf 16 / medium、BT.709、AAC 192k，ffprobe 断言 | `output/final.mp4` |
| `covers` | 占位符门禁 → 16:9 与 4:3 封面 SVG → PNG，断言 PNG 格式、尺寸与封面文本边界 | `output/cover_16x9.png`（1920×1080）、`output/cover_4x3.png`（1600×1200）、`output/cover.png` |
| `meta` | 占位符门禁 → 读取 `activity.title/subtitle/intro`，自动剥离简介末尾的流水线元信息句后直接打印（不写文档） | 终端输出 |

成片音轨链路固定为：**主 SVG 内嵌 CodeAudio 轨道 → `build/svg_audio.wav` → FFmpeg 封装 MP4**。

## 配音与音频（均在 `script.json` 配置）

- 旁白：`edge-tts` 女声逐场景并发合成，词级边界用于对齐 `caption_switch`、`beats` 与画面揭示；`pronunciations` 做发音纠正。
- 响度：按 ITU-R BS.1770 立体声测积分响度，迭代增益落到 −16 LUFS ± 0.05，峰值用 tanh 软限幅至 −1 dBFS 以内。
- 配乐/音效：`numpy` 原创合成；每个场景的 `sfx` 写明类型（whoosh/pop/ding）、触发点（秒偏移或 `beats` 键）与增益。
- CodeAudio：24 kHz、hop=384、全局 top-288、每频段至少 16 强系数、`qmax=255`；SVG 解码重建 SNR 门禁 ≥ 42 dB。

## 场景模板（script.json 结构）

每个场景是 `video.scenes` 里的一项，`layout.type` 从 15 种通用版式中选一种，按内容自由组合；`layout` 里的文字全部是占位符。

### 关系语义：并列 vs 递进（必填，强校验）

**每个非 `hero` 场景都必须写 `layout.relation`**，且必须与版式语义匹配；`verify` 和 `svg` 阶段会拒绝不匹配的组合。`render_scene` 会在画面右上角显示「关系 · 并列 / 递进 / 层级 …」徽章，避免把并列因素画成先后步骤。

| `layout.type` | 允许的 `layout.relation` | 适用内容 | 画面模板 |
| --- | --- | --- | --- |
| `hero` | 可省略 | 开场定调 | 左：kicker + 大标题 + 公式卡 + 说明；右：按 `layout.motif` 选主视觉（`orbit` / `chain` / `grid` / `wave` / `bars` / `nodes`） |
| `cards` | `parallel` | **并列**概念（无先后） | 2–3 张并列卡片，各自按 beat 揭示，无箭头 |
| `split` | `parallel` | 定义 / 条件 / 反例（左右并列） | 左公式卡 + 右编号要点，无箭头 |
| `list` | `parallel` | **并列**性质 / 分类（无先后） | 3 行编号卡片列表，无箭头；有先后请用 `flow` |
| `bars` | `quantitative` | 分量对比 / 分布 | 横向条形账本 + 结论条 |
| `formula` | `parallel` | 公式与并列条件 | 居中大公式卡 + 编号条件 |
| `compare` | `contrast` | 两个视角对照 | 左右双栏 + 底部结论条 |
| `table` | `contrast` / `parallel` | 多维度对比 | 表头 + 交替底色行 + 结论条 |
| `chain` | `sequence` | 重复单元 / 固定序列 | 单元卡片成链 + 连接线 + 方括号与重复次数 n |
| `layers` | `hierarchical` | 层级 / 逐级展开 | 逐层缩进的阶梯色带 |
| `flow` | `progressive` | **递进**步骤 / 时间顺序 / 因果链 | 带编号与箭头的横向流程卡；**禁止用于并列因素或分类** |
| `cycle` | `cycle` | 闭环循环 | 中心圆 + 环形分布节点与连线 |
| `grid` | `parallel` / `contrast` | 2×2 分类 / 矩阵（象限为并列） | 四象限色块 + 可选坐标轴标签 |
| `axis` | `continuous` / `progressive` | 连续谱 / 数轴 / 阶段推进 | 数轴 + 标记点 + 悬浮说明卡 |
| `closing` | `parallel` | 收束：并列要点回顾 | 大字标题 + 并列要点卡（分隔点，无箭头）+ 自定义 `footer` |

> 速记：**并列用 `cards / list / grid / table / split / formula / closing`；递进用 `flow`；层级用 `layers`；连续用 `axis`；循环用 `cycle`。** 需要箭头就只能是真正的先后/因果递进，不能把“三条并列路径、四个并列原因”塞进 `flow`。

场景通用字段：`id, label, voice, captions[2], caption_mark, duration_pad, beats{键: 旁白子串}, sfx[{kind, at, gain}], layout{type, relation, kicker, ...}`。`beats` 的值与 `caption_mark` 必须是 `voice` 的子串；`layout` 中每个 `data-beat` 元素在 `src/anim.js` 里按同名 beat 自动揭示，无需写场景专属动画代码。

**结构与语义校验**：`script.schema.json` + `tools/schema.py` 在 `schema.py`、`verify`、`svg` 与 `covers` 中统一执行（`jsonschema` Draft 2020-12 + 跨字段规则）：必填字段/枚举、`slug` 格式、亮色主题、场景 `id` 唯一、`beats` 与 `caption_mark` 经发音替换后仍是旁白子串、`cards/split/list/layers/flow` 的 `beats` 数 ≥ 条目数（`cycle` 按 `nodes`、`grid` 按 `quadrants`、`axis` 按 `markers`）、`flow` 至少 2 步、`table` 固定 3 列、`axis.pos ∈ [0,1]`、`closing.footer` 可选等。各版式字段：
- `hero`：kicker / title / formula / note / motif
- `cards`、`list`：kicker / items[{title,text}]
- `split`：kicker / formula / formula_note / items[]
- `bars`：kicker / title / items[{label,value}] / note
- `formula`：kicker / formula / items[]
- `compare`：kicker / left{title,text} / right{title,text} / conclusion
- `table`：kicker / columns[] / rows[][] / note
- `chain`：kicker / title / units[{label,sub} 或字符串] / bracket_label / repeat / note
- `layers`：kicker / items[{title,text}]
- `flow`：kicker / items[{title,text}]
- `cycle`：kicker / center / nodes[{title,text}]
- `grid`：kicker / quadrants[{title,text}] / x_axis[左,右] / y_axis[上,下]
- `axis`：kicker / title / left_label / right_label / markers[{label,pos,note}] / note
- `closing`：kicker / headline / points[] / footer（可选，默认“要点回顾”，必须由内容提供，不再写死主题文案）

### 主题与封面主视觉

`activity.theme` 选**亮色**配色：`paper`（默认暖纸）、`sage`（浅青绿）、`sunset`（暖霞）、`sky`（晴空浅蓝）、`lilac`（浅紫）；同一套版式在不同主题下背景、卡片、强调色与网格都会变化。**模板硬性要求亮色**：不定义深色主题，`theme.py` 会校验背景亮度 ≥ 0.72、正文对比度 ≥ 7.0、次要文字 `muted/card` ≥ 4.4、强调色块文字 `on_accent` 对各强调色 ≥ 3.0，深色或不符合要求的主题直接报错；`row_alt`、`on_accent`、`track` 等 token 全部数据化，`visuals.py` 与 `covers.py` 不再硬编码色值（封面渲染器是实例级，不依赖模块级可变全局）。`activity.cover_motif` 选封面主视觉（`orbit` / `chain` / `grid` / `wave` / `bars` / `nodes`，缺省时取首个 hero 场景的 `layout.motif`），`cover_kicker`、`cover_formula`、`cover_chips[]` 控制封面眉题、公式卡与底部标签；不同内容可得到完全不同的封面构图。

## 目录

```text
explainer-video-pipeline/
├── script.json            # 唯一输入（模板占位）：场景旁白/字幕/节拍/音效/layout、配音参数、标题简介
├── tools/
│   ├── pipeline.py        # 唯一入口：阶段调度、并行渲染、校验、环境自检
│   ├── audio.py           # 阶段 audio：TTS + 响度 + 配乐音效 + 时间线 + SRT
│   ├── codeaudio.py       # 阶段 tracks：CodeAudio 编码器与轨道库
│   ├── visuals.py         # 阶段 svg：按 layout.type 通用渲染主 SVG + 语音测试页
│   ├── placeholders.py    # 占位符门禁：生产必须显式 placeholder:false
│   ├── schema.py          # script.schema.json 结构 + 跨字段语义校验
│   ├── manifest.py        # 内容哈希构建清单（替代 mtime 判新鲜度）
│   ├── theme.py           # 5 套亮色主题 token 与对比度门禁
│   ├── relations.py       # 版式-关系语义矩阵（并列/递进/层级…）
│   ├── svgkit.py          # 共享 SVG 转义 / 中文折行
│   ├── checks.py          # 阶段 verify：静态/DOM/分段揭示/文本越界重叠 + 解码
│   └── covers.py          # 阶段 covers：16:9 / 4:3 PNG 封面 + 文本边界断言
├── tests/                 # pytest 单元测试（占位符/主题/关系/schema/清单/封面）
├── .github/workflows/ci.yml  # CI：compileall + 模板门禁 + pytest
├── src/
│   ├── anim.js            # 手写：通用 data-beat 揭示、字幕与进度时间轴
│   ├── codeaudio.js       # 手写：CodeAudio 浏览器解码器
│   └── 主 SVG / 封面 SVG（生成物，不入库）
├── skills/explainer-video-pipeline/  # 项目 Skill：任意新主题的通用制作指南
├── build/                 # 中间产物（gitignore，可随时重建）
├── output/                # 发布物（gitignore）：final.mp4、cover*.png、subtitles.srt
├── script.schema.json     # script.json JSON Schema（Draft 2020-12）
├── requirements.txt / requirements-dev.txt
└── README.md
```

## 校验内容

- **占位符门禁**：`tools/placeholders.py` 扫描顶层 `placeholder`（生产必须显式 `false`，缺失/非布尔/真值均阻断）与用户可见文案；`verify` 与所有交付阶段（`render/mp4/covers/meta/all`）阻断，`status` 标 `BLOCKED`。
- **结构与语义校验**：`script.schema.json` + `tools/schema.py` 校验字段形状、枚举、唯一 id、旁白锚点、beats 数量覆盖、flow 步数、axis 范围等；`svg`/`verify`/`covers` 统一执行。
- **亮色主题门禁**：`tools/theme.py` 仅保留 5 套亮色主题，并校验背景亮度、正文/次要文字/强调色块对比度；`covers.py`、`visuals.py` 与 `verify` 拒绝深色或未知主题。
- **关系语义门禁**：`tools/relations.py` + schema 校验每个非 `hero` 场景的 `layout.relation` 与 `layout.type` 匹配，且每个条目都有 beat。
- **static**：占位符门禁、schema 校验、SVG 轨道数 = 场景数、无外链音频、时间线与 `script.json` 场景/字幕一致、`anim.js` 引用的元素 ID 齐全、SVG 轨道均为内嵌、简介剥离规则自检。
- **default**：在 static 基础上跑 Chromium 主 SVG DOM 断言（逐场景 active、字幕切换、标签、`data-beat` 延迟揭示），并在每场景末时刻断言活动场景文本均在安全区（x 55–1870、y 105–890）且可见文本不重叠；解码音轨并断言时长一致、相对原始混音 SNR ≥ 42 dB。`visuals.py` 的 `_fit()` 在文案折行后超出版式行数上限时直接报错（提示精简），不再用 `[:N]` 静默截断。
- **full**：再加语音测试页的解码/播放/暂停/重播断言（需先 `svg --with-voice-test`）。
- **mp4 / covers**：产出后用 ffprobe / Pillow 断言规格；封面还会在 Chromium 中检查文本越界/重叠；不合规直接失败。
- **内容哈希与测试**：`build/manifest.json` 按输入文件内容哈希判断阶段新鲜度，并按 `stage_extra()` 只投影各阶段相关的 `script.json` 字段（audio 看旁白/节拍/音效，svg 看画面文案/版式/主题，covers 看封面配置，mp4 只看标题元数据）；改 `theme.py`/`visuals.py`/schema 会正确失效，`touch` 不会误重建；`pytest` 覆盖占位符、主题对比度、关系矩阵、schema、manifest、阶段投影与封面自动折行；CI 运行 `compileall`、模板门禁与全部单测。

## 标题、简介与封面

- 标题与简介：不写文档，`python3 tools/pipeline.py meta` 直接从 `script.json` 的 `activity.title/subtitle/intro` 打印。简介只保留内容本身：`intro` 可保留完整草稿，流水线自动剥离末尾连续的元信息句（纯代码 SVG 动画、章节/场景数、时长、fps、分辨率等），正文不受影响，`verify --level static` 会校验该规则。
- 封面：`output/cover_16x9.png`（PNG，1920×1080）、`output/cover_4x3.png`（PNG，1600×1200），`output/cover.png` 与 16:9 同源；封面只用 PNG，不用 JPG。标题最多 4 行、副标题最多 3 行、公式卡最多 2 行，均按可用宽度自动缩字号并完整折行（不再只取首行/静默截断）；仍放不下会明确报错要求精简，并用 Chromium 断言文本不越界、不重叠。
- 成片元数据：`output/final.mp4` 的 `title` 元数据直接取 `activity.title`，合成后用 ffprobe 断言与脚本一致；标题变化会通过 manifest 触发重新封装。
- 成片：`output/final.mp4`（H.264、1920×1080、24 fps，AAC 48 kHz 192k）。

## 说明与限制

- 渲染依赖 Chromium（`/usr/local/bin/chromium`）与 Noto CJK 字体；主 SVG 文件名取 `activity.slug`（默认 `template`）。换主题只需替换 `script.json` 的 `activity` 与 `scenes`（含 `layout`），可选扩展 `tools/visuals.py` 新增版式渲染器（详见 `skills/explainer-video-pipeline/SKILL.md`）。
- 仓库只保存源码与脚本；`build/`、`src/*.svg`、`output/` 下的生成物均已列入 `.gitignore`，不入库。本地跑测试：`pip install -r requirements-dev.txt && pytest -q`。

## License

MITNC-1.1 — see [LICENSE](LICENSE).
