---
name: explainer-video-pipeline
display_name: "讲解视频流水线"
description: 用纯代码 SVG + CodeAudio 流水线制作任意主题的中文知识讲解/投稿视频（文字稿模板 → 女声旁白 → 暖纸面 SVG 动画 → 内嵌音频 → MP4 → PNG 封面）。当用户要求“做一个主题讲解视频/投稿视频”“基于讲解视频流水线新开一支视频”“改 script.json / layout / 配音 / 标题简介 / 重跑或校验流水线”时使用；适用于任何学科主题，仓库只保存通用模板，不含具体视频内容。
---

# 讲解视频流水线

这套工程把“任意主题的文字要点”变成完整投稿视频，不调用视频生成模型：`script.json` 驱动全流程，纯代码生成暖纸面 SVG 动画帧，音频按 CodeAudio（`<cosine>` + `<band>`）编码进 SVG 并在浏览器内解码，最终合成 MP4 并导出 PNG 封面。

工程位于仓库 `shushuzn/explainer-video-pipeline` 的根目录（工作区父目录的 `explainer-video-pipeline/`）：**所有主题都在这个仓库的根目录上迭代，不新建 GitHub 仓库，也不嵌套 `videos/` 等多套工程**；换主题时只替换根目录的 `script.json`（activity + scenes + layout），工具代码保持通用，不必为单个视频写定制美术或断言。

## 一、把主题变成脚本

1. 拆要点：把用户给的标题/要点拆成 8–14 个场景。常用叙事骨架（按主题取舍）：
   - `title` 开场：一个悬念问句 + 本期核心结论；
   - `prereq` 前置知识：3 张卡片补齐必要概念（可选，内容需要时必加）；
   - 定义/算子：主角对象与公式；
   - 关键性质/不变量：3–4 条并列卡片；
   - 可视化直觉：条形账本、柱状谱、对比图、流程链等；
   - 量化/上界/分类讨论：公式块 + 分条条件；
   - 对比/统一/反例/推论；
   - `closing` 收束：一句结论 + 3–4 张要点卡。
2. 写 `script.json`：
   ```jsonc
   {
     "placeholder": true,  // 模板保持 true；真实主题脚本必须显式写 "placeholder": false（缺省会阻断）
     "activity": { "slug": "template", "title": "...", "subtitle": "...", "intro": "完整简介草稿（可保留结尾统计句，meta 会自动清洗）", "tags": ["..."], "format": "纯代码 SVG 动画", "cover_kicker": "可选封面眉题", "cover_formula": "可选封面公式占位" },
     "video": {
       "fps": 24, "width": 1920, "height": 1080,
       "voice": "zh-CN-XiaoxiaoNeural", "voice_rate": "-4%", "voice_pitch": "+0Hz", "voice_volume": "+0%",
       "audio": { "target_lufs": -16.0, "peak_dbfs": -1.0, "bgm": true, "bgm_gain": 0.3, "sfx": true, "sfx_gain": 0.5 },
       "tts_timeout": 30,
       "scenes": [ { "id": "title", "label": "开场 / 主题", "voice": "旁白全稿（口语化，60–140 字/场景）",
                     "captions": ["上半句", "下半句"], "caption_mark": "旁白子串",
                     "duration_pad": 1.15, "beats": { "k1": "旁白子串1", "k2": "旁白子串2" },
                     "sfx": [ {"kind": "whoosh", "at": "-0.08", "gain": 0.7} ],
                     "layout": { "type": "cards", "kicker": "00 · 前置知识",
                                 "items": [ {"title": "概念 A", "text": "一句话占位"}, {"title": "概念 B", "text": "一句话占位"} ] } } ]
     },
     "pronunciations": { "符号": "读法" }
   }
   ```
   - **`scenes` 必须在 `video.scenes` 下**；每个场景 `captions` 两段，第二段用于后半句，`caption_switch` 由词边界自动算。
   - **`beats` 的值、`caption_mark` 必须是 `voice` 的子串**（发音替换后），否则时间线拿不到节拍；`sfx.at` 可用秒偏移或 beats 键名。
   - 旁白公式/符号写成便于 TTS 朗读的中文（如“X 的转置”“V 减一”），英文术语可保留；`pronunciations` 做兜底替换。
   - `layout.type` 取 15 种通用版式之一，**按内容形状选择，不要每期都用同一组图**：`hero`（开场；可配 `motif`: orbit/chain/grid/wave/bars/nodes）、`cards`、`split`、`list`、`bars`、`formula`、`compare`、`table`、`chain`（重复单元/序列）、`layers`（层级/逐级）、`flow`（**仅递进**步骤/时间/因果）、`cycle`（闭环/循环）、`grid`（四象限）、`axis`（数轴/连续谱/阶段）、`closing`（收束）。字段见 README「场景模板」。
   - **每个非 `hero` 场景必须写 `layout.relation`，且必须与版式匹配**：`cards/split/list/formula/closing → parallel`；`flow → progressive`；`layers → hierarchical`；`chain → sequence`；`cycle → cycle`；`compare → contrast`；`table → contrast` 或 `parallel`；`grid → parallel` 或 `contrast`；`axis → continuous` 或 `progressive`；`bars → quantitative`。`tools/relations.py` 在 `svg`/`verify` 中强校验；`layout.relation` 只用于语义门禁，不在画面右上角显示关系徽章。
   - **结构/语义由 schema 统一校验**：`script.schema.json` + `tools/schema.py` 在 `schema.py`、`verify`、`svg`、`covers` 执行；除字段形状/枚举外，还要求场景 id 唯一、`beats` 与 `caption_mark` 经发音替换后仍是旁白子串、`beats` 数覆盖所有条目（`cards/split/list/layers/flow` 按 items、`cycle` 按 nodes、`grid` 按 quadrants、`axis` 按 markers）、`flow` 至少 2 步、`table` 固定 3 列、`axis.pos` 在 0–1。
   - **并列与递进绝不能混**：并列原因/分类/因素/要点用 `cards`、`list`、`grid`、`table`、`closing`，**禁止用 `flow` 的箭头**；只有真正有先后顺序、时间顺序或因果递进才用 `flow`；逐级展开用 `layers`；数轴/代际/阶段用 `axis`。写旁白与选版式前先判断关系，再落字段。
   - `activity.theme` 只能选**亮色**主题（`paper`/`sage`/`sunset`/`sky`/`lilac`）；模板硬性要求亮色，禁止深色主题，`theme.py` 会校验背景亮度 ≥ 0.72、正文对比度 ≥ 7.0、次要文字 `muted/card` ≥ 4.4、强调色块文字 `on_accent` 对各强调色 ≥ 3.0；`row_alt`/`on_accent`/`track` 等 token 全部数据化，`visuals.py` 与 `covers.py` 不再硬编码色值；`activity.cover_motif`、`cover_kicker`、`cover_formula`、`cover_chips` 控制封面构图，使不同主题的封面与成片画面明显不同。

## 二、通用美术与动画

1. `tools/visuals.py` 的 `build_main()` 是**通用版式渲染器**：按场景的 `layout.type` 生成画面，所有带 `data-beat="键"` 的元素由 `src/anim.js` 在对应 beat 自动揭示；不需要为某个视频手写 `if (idx === N)` 分支或专属元素 id。
   - 画布 1920×1080，纸色 `#f4efe3`，墨色 `#1d2635`，主色红 `#d34a32` / 蓝 `#2f5fb3` / 金 `#b98525` / 绿 `#2f8573`；
   - 视觉语汇：白底圆角卡片（`paperShadow` + 色条）、公式框（左侧色条 + `serif`）、编号要点、横向条形图、左右双栏对比、流程小卡；底部字幕条、顶栏、进度条由固定 chrome 提供，场景内容限定在安全区（x 55–1870、y 105–890）；
   - 需要新画面时，在 `render_scene()` 中新增一种 `layout.type` 渲染器（用 `g(beat=键)` 包裹需要揭示的元素）或在 `motif()` 中新增主视觉，不要往工具里写死某个主题的文案或公式；配色统一放 `tools/theme.py`，SVG 转义与中文折行用共享的 `tools/svgkit.py`。
2. `build_voice()` 语音时间线函数通用，直接沿用；主 SVG 文件名取 `activity.slug`（默认 `src/template.svg`）。
3. `src/anim.js`：只做 `.scene` 切换、`[data-beat]` 揭示、字幕/标签/进度条与 `caption_switch` 切换；不要写死场景数量或具体 beat 名称。
4. `tools/covers.py`：从 `activity.title` 拆主标题，配 `subtitle`、`cover_kicker`/`cover_formula`/`cover_chips` 与 `cover_motif`（orbit/chain/grid/wave/bars/nodes）主视觉，使用 `activity.theme` 配色；渲染器是 `CoverRenderer` 实例、不依赖模块级可变全局色值，并复用 `svgkit` 与主题 `row_alt`/`on_accent` token；标题最多 4 行、副标题最多 3 行、公式卡最多 2 行，按左侧安全宽度自动缩字号并完整折行（`_fit_lines`/`_fit_title`，放不下直接报错，不静默截断）；输出 `cover_16x9.png`（1920×1080）与 `cover_4x3.png`（1600×1200），`cover.png` 复制 16:9。**只出 PNG，不出 JPG**；Chromium 截图前会断言封面文本不出画布/不重叠，两个比例分别调坐标。

## 三、换主题时的改动清单

只改 `script.json`（`activity.slug/title/subtitle/intro/tags` 与 `video.scenes` 的旁白、字幕、beats、layout）即可产出新主题：
- 主 SVG 文件名自动取 `activity.slug`，`tools/pipeline.py`、`tools/checks.py`、`tools/visuals.py` 均已动态读取；
- `tools/checks.py` 的分段揭示断言是通用的（每个场景取最晚 `data-beat` 元素，校验开场隐藏、到 beat 后显示），无需逐视频改写；
- 不要为单个视频把主题内容写进 README / Skill / 工具代码；仓库中的 `script.json` 保持模板占位并保留顶层 `"placeholder": true`；真实主题脚本必须替换所有占位符并**显式写入 `"placeholder": false`**（缺失/非布尔/真值都会被占位符门禁阻断）后才能通过 `verify`；
- 生成脚本时逐场景标注 `layout.relation`：先把内容关系判断为并列/递进/层级/序列/循环/对照/量化/连续，再选匹配版式；不要把并列分类放进 `flow`，也不要把递进步骤放进 `list`/`cards`；`closing` 的 `points` 是并列回顾，可用可选 `footer` 定制底部标签（缺省“要点回顾”）。
- 推送时只 commit/push 到原仓库 `explainer-video-pipeline`，不要另建仓库，也不要在仓库里再嵌套一套工程副本。

## 四、流水线与交付

```bash
python3 tools/pipeline.py doctor         # 环境自检
python3 tools/pipeline.py audio          # 并发 TTS（缓存）+ BGM/SFX + BS.1770 -16 LUFS + SRT
python3 tools/pipeline.py tracks         # 24 kHz hop=384 top-288 q255 CodeAudio 轨道
python3 tools/pipeline.py svg            # 生成主 SVG（内嵌音轨）
python3 tools/pipeline.py verify         # 占位符门禁 + schema + static + Chromium DOM/文本越界重叠 + 解码 + SNR≥42 dB 门禁
python3 tools/pipeline.py preview        # 每场景 3 帧 -> build/preview/，拼图抽检版式
python3 tools/pipeline.py covers         # PNG 封面（断言格式、尺寸与封面文本边界）
python3 tools/pipeline.py meta           # 终端直接打印标题与简介（不写文档）
```

- 阶段新鲜度由 `build/manifest.json` 的**输入内容哈希**决定（不再看 mtime），并且 `stage_extra()` 只投影各阶段相关的 `script.json` 字段：audio 看旁白/节拍/音效/配音参数，svg 看画面文案/版式/主题，covers 只看封面配置，mp4 只看标题元数据。因此改 `activity.intro` 不会让 audio/svg/covers/mp4 失效，改封面配置不会让 audio 失效，改标题会失效 svg/covers/mp4。`touch` 不会误重建；显式运行 `verify`/`covers` 会强制执行；`--force` 全量重建。
- `render`（无损 PNG 逐帧）约 6–9 分钟、`mp4`（x264 crf16 medium + AAC 192k）约 2–3 分钟：**用后台/nohup 启动并轮询 `build/render.log` 与 `build/frames` 数量**，不要在前台命令里干等；并行 worker 数按 `min(CPU 核数, 4, 可用内存 / 1200MB)` 收敛（可用内存取 `/proc/meminfo` 与 cgroup v2/v1 配额的较小值），避免多个 Chromium 触发内存压力；`status` 逐项确认 ok / STALE。
- 交付：视频（`output/final.mp4`）与封面 PNG 用 `<RichMediaCard>` 传绝对路径；字幕等文档才用 `present_files`。标题与简介直接在回复里给出。
- `build/`、`output/*`、`src/*.svg` 已在 `.gitignore`，成品不入库；**只有用户明确说“推送”才 commit/push**。
- **占位符门禁**：模板 `script.json` 保持顶层 `placeholder: true`；生产脚本必须显式 `"placeholder": false`（缺省、非布尔或为真值都阻断）。只要标记不合格或文案中出现 `{{变量}}`、`占位`、`待填/待补/待定/TODO/TBD/FIXME/Placeholder`、`替换为/成你的内容`、`示例标题/文案/内容/描述/数据`、`模板场景/标题/文案/内容`、`这里是…模板/占位/示例`，`verify / render / mp4 / covers / meta / all` 会 `blocked`（退出码 2），`status` 显示 `BLOCKED`。**有占位符时禁止说视频制作完成或已交付**。`preview` 仅用于草稿抽检，不能视为成品。

## 五、硬性规则与质量红线

- 标题/简介：`meta` 直接打印，不写 title/intro 文档；`intro` 可保留完整草稿，流水线自动剥离末尾的“流水线元信息句”（纯代码 SVG 动画、N 个章节/场景、约 X 分钟/分半/秒、fps、分辨率等），正文不受影响；`verify --level static` 会校验清洗规则和内置断言，**不要用针对单个视频的截止标记**。
- 封面/图片类交付物默认 PNG，保留无损，标题简介标注 PNG 尺寸。
- **模板必须亮色**：只允许 `paper` / `sage` / `sunset` / `sky` / `lilac` 五套亮色主题（见 `tools/theme.py`），不定义任何深色主题；`get_theme()` 强制校验背景亮度、正文/次要文字/强调色块对比度，未知或空主题名也直接失败；`verify` 同样检查 `activity.theme`。配色只用主题 token（`bg/card/ink/ink2/muted/rule/row_alt/on_accent/soft_*/track/accents`），不要在渲染器里写死色值。
- **模板不得写死主题文案**：`closing` 底部徽章由 `layout.footer` 提供（缺省“要点回顾”），不得在 `visuals.py`/`covers.py` 里硬编码“核心命题·成立条件”等具体内容；`closing` 要点是并列回顾，画面只用分隔点不用箭头。
- 视频与源 SVG 中**不得出现参考开源项目名（如 qwen）**，仅 README 可提；不要把“视频生成模型”当卖点。
- 配音固定走现有 `edge-tts` 女声 + CodeAudio 内嵌链路；用户没明说时不要引入别的 TTS/音频方案。
- 改标题/简介不必重渲染；改旁白、字幕、节拍或美术必须重跑对应阶段并让 `verify` 通过、`status` 全 ok。交付前先确认 `status` 的占位符门禁为 ok（非 BLOCKED）。

## 六、常见坑

- 文件必须在 `tools/` 与 `src/codeaudio.js` 正确位置，否则 import/脚本加载失败。
- `src/codeaudio.js` 的 `synthesize()` 峰值处理必须用**逐采样软膝限幅**（仅超出 `peakLimit` 的采样处），不能对整条轨道等比例缩放：整轨缩放会让重建电平偏低、单场景 SNR 掉到 20 dB 上下；正确实现全片 SNR ≈ 46 dB。
- 阶段是否最新看 `build/manifest.json` 内容哈希与 `stage_extra()` 投影：只改 `activity.intro` 时 audio/svg/covers/mp4 仍为 ok（verify/meta 会重查简介清洗）；改 `activity.title` 需重跑 `svg`、`covers`、`render`、`mp4`（标题会进顶栏和 MP4 metadata）；改旁白/字幕/节拍需按 audio → tracks → svg → verify → render → mp4 重跑；不要用 `touch` 或手改 mtime 绕过。
- `mp4` 的 `title` 元数据直接取 `activity.title`，合成后 ffprobe 断言一致；manifest 的 mp4 投影包含标题，改标题会触发重新封装。
- 改代码后先跑 `pytest -q`（覆盖占位符、主题对比度、关系矩阵、schema、manifest、阶段投影、并发夹紧、封面自动折行与 svgkit）；CI 位于 `.github/workflows/ci.yml`，会运行 `compileall`、模板占位门禁与全部单测。
- `preview` 的关键帧是 `build/preview/scene_*_c.jpg`（每场景末帧，全部揭示后）；`verify` 已在 Chromium 中对每场景末时刻断言文本越界（x 55–1870、y 105–890）与可见文本重叠。`visuals.py` 的 `_fit()` 会在文案超出版式行数上限时直接报错（不再静默截断）；失败时按报错精简文案，或回改 `visuals.py` 的渲染器。
- 字幕条字号由 `anim.js` 按文本长度自动降档，长公式放画面卡片，不要塞进 `captions`。
