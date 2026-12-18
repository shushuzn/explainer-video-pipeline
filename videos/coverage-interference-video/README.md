# coverage-interference-video

讲解视频《覆盖率—干扰守恒律：此消彼长，总量守恒》的纯代码生产工程。不调用视频生成模型：`script.json` 写清旁白、字幕与节拍 → edge-tts 女声生成旁白与词边界 → 暖纸面 SVG 动画按节拍分段揭示 → 混音按 CodeAudio 格式（`<cosine>` + `<band>`）编码进 SVG → SVG 内嵌解码器还原 PCM → 逐帧渲染并合成 MP4，同时导出字幕、PNG 封面与标题简介。早期 SVG 版式与动效参考过阿里的 Qwen-SVG 项目，成片与源 SVG 中不出现该名称。

## 内容结构（11 场景 · 约 3 分半）

| # | 场景 | 讲什么 |
| --- | --- | --- |
| 0 | 开场 / 守恒律 | 覆盖与干扰能否同时最优？此消彼长，总量守恒 |
| 1 | 00 / 前置知识 | 矩阵·秩·迹·Frobenius 范数；U、Q、K、H、h；Softmax 逐列平移不变 |
| 2 | 01 / 算子 M | M = UᵀKᵀQU，M̃ = ΠM，Π = I − (1/V)11ᵀ |
| 3 | 02 / 逐列平移 | M → M + 1aᵀ 后 M̃ 不变；覆盖率、干扰变异系数、方差信号比、谱有效秩四个不变量 |
| 4 | 03 / 守恒账本 | 覆盖率↑ 干扰↓，账本总量不变 |
| 5 | 04 / 有效秩上界 | eff-rank = (tr)²/‖·‖_F² ≤ min(h, rank(U), V−1) |
| 6 | 05 / 两个瓶颈 | 头维度不足与表示各向异性过强是同一个量 |
| 7 | 06 / 多头不能救 | H 头且 Hh = d，|Voc| > d + H ⇒ 干扰消不掉 |
| 8 | 07 / Sink 收紧 | 每头留一维给 attention sink（h ≥ 2），条件收紧为 V ≤ d |
| 9 | 08 / 推论 | 多头不在摊薄干扰；上限由 H·h、rank(U)、|Voc| 三者平衡决定 |
| 10 | 收束 / 两面 | 覆盖与干扰此消彼长但总量守恒；头维度与各向异性是同一条约束的两面 |

## 一条命令跑完全流程

```bash
pip install -r requirements.txt
python3 tools/pipeline.py doctor      # 环境自检
python3 tools/pipeline.py all         # audio -> tracks -> svg -> verify -> render -> mp4 -> covers -> meta
python3 tools/pipeline.py preview     # 每场景 3 帧预览图 -> build/preview/
python3 tools/pipeline.py status      # 产物新鲜度与上次各阶段耗时
```

已完成阶段自动跳过，`--force` 忽略缓存；渲染默认按 CPU 核数并行并输出进度/ETA；`--only-scenes 2,3` 只渲指定场景；`--with-voice-test` 额外生成语音测试页并跑 full 级校验。

### 常用快捷命令

```bash
python3 tools/pipeline.py sample --scene 2        # 秒级试音：TTS -> CodeAudio -> SVG 解码 -> WAV
python3 tools/pipeline.py sample --scene 2 --mix  # 听成片混音：旁白+配乐+音效+响度归一
python3 tools/pipeline.py verify --level static   # 秒级静态校验
python3 tools/pipeline.py verify                  # 静态 + 主 SVG DOM + 解码 + SNR 门禁
python3 tools/pipeline.py verify --level full     # 再加语音测试页播放/暂停/重播
```

## 阶段一览

| 阶段 | 作用 | 产出 |
| --- | --- | --- |
| `audio` | 女声 TTS（`zh-CN-XiaoxiaoNeural`，并发+缓存）+ 词边界 + 原创配乐/音效 + BS.1770 响度归一 + 字幕 | `build/timeline.json`、`build/mix.wav`、`output/subtitles.srt` |
| `tracks` | 把混音编码为 11 条 CodeAudio 轨道（24 kHz、hop 384、top-288、qmax 255） | `build/tracks/track_*.xml`、`index.json` |
| `svg` | 生成自包含动画 SVG（暖纸面风格：卡片、公式块、账本条形、时间线歌词条） | `src/coverage_law.svg`、可选 `src/voice_test.svg` |
| `verify` | 静态 / Chromium DOM / 分段揭示 / 解码 / SNR ≥ 42 dB | `build/svg_audio.wav` |
| `render` | 无损 PNG 逐帧截图（断点续渲、`.stamp.json` 判定失效） | `build/frames/frame_%05d.png` |
| `mp4` | PNG 帧 + SVG 解码音轨 → x264 crf 16 / medium、BT.709、AAC 192k，ffprobe 断言 | `output/final.mp4` |
| `covers` | 16:9 与 4:3 封面 SVG → PNG，断言 PNG 格式与尺寸 | `output/cover_16x9.png`（1920×1080）、`output/cover_4x3.png`（1600×1200）、`output/cover.png` |
| `meta` | 读取 `activity.title/subtitle/intro`，自动剥离简介末尾的元信息句后打印（不写文档） | 终端输出 |

成片音轨链路固定为：**主 SVG 内嵌 CodeAudio 轨道 → `build/svg_audio.wav` → FFmpeg 封装 MP4**。

## 配音与音频（均在 `script.json` 配置）

- 旁白：`edge-tts` 女声逐场景并发合成，词级边界用于对齐 `caption_switch`、`beats` 与画面揭示；`pronunciations` 做发音纠正。
- 响度：按 ITU-R BS.1770 立体声测积分响度，迭代增益落到 −16 LUFS ± 0.05，峰值用 tanh 软限幅至 −1 dBFS 以内。
- 配乐/音效：`numpy` 原创合成；每个场景的 `sfx` 写明类型（whoosh/pop/ding）、触发点（秒偏移或 `beats` 键）与增益。
- CodeAudio：24 kHz、hop=384、全局 top-288、每频段至少 16 强系数、`qmax=255`；SVG 解码重建 SNR 门禁 ≥ 42 dB。

## 目录

```text
coverage-interference-video/
├── script.json            # 唯一输入：11 场景旁白/字幕/节拍/音效、配音参数、标题简介
├── tools/
│   ├── pipeline.py        # 唯一入口：阶段调度、并行渲染、校验、环境自检
│   ├── audio.py           # 阶段 audio：TTS + 响度 + 配乐音效 + 时间线 + SRT
│   ├── codeaudio.py       # 阶段 tracks：CodeAudio 编码器与轨道库
│   ├── visuals.py         # 阶段 svg：主 SVG 美术与时间线+语音测试页
│   ├── checks.py          # 阶段 verify：静态/DOM/分段揭示校验 + 音频解码
│   └── covers.py          # 阶段 covers：16:9 / 4:3 PNG 封面
├── src/
│   ├── anim.js            # 手写：11 场景动画与字幕时间轴
│   ├── codeaudio.js       # 手写：CodeAudio 浏览器解码器
│   ├── coverage_law.svg   # 生成：主 SVG（内嵌 11 条音轨）
│   └── cover_16x9.svg / cover_4x3.svg（生成）
├── build/                 # 中间产物（gitignore，可随时重建）
├── output/                # 发布物（gitignore）：final.mp4、cover*.png、subtitles.srt
├── refs/                  # 参考 SVG，不参与成片
├── requirements.txt
└── README.md
```

## 校验内容

- **static**：SVG 轨道数 = 场景数（11）、无外链音频、时间线与 `script.json` 字幕一致、`anim.js` 引用的元素 ID 齐全、SVG 文本不提 Qwen-SVG（仅本 README 可提）。
- **default**：在 static 基础上跑 Chromium 主 SVG DOM 断言（逐场景 active、字幕切换、标签、`inv-1 / op-grid / rk-min / sk-tight` 按 `beats` 延迟揭示），解码音轨并断言时长一致、相对原始混音 SNR ≥ 42 dB。
- **full**：再加语音测试页的解码/播放/暂停/重播断言。
- **mp4 / covers**：产出后用 ffprobe / Pillow 断言规格，不合规直接失败。

## 交付的封面与标题

- `output/cover_16x9.png`：PNG，1920×1080；`output/cover_4x3.png`：PNG，1600×1200；`output/cover.png` 与 16:9 同源。
- 标题与简介：不生成文档，`python3 tools/pipeline.py meta` 直接打印 `script.json` 里的 `activity.title` / `activity.intro`。简介只保留内容本身：`script.json` 的 `intro` 可以保留完整草稿，流水线在 `meta` 阶段自动剥离末尾连续的「元信息句」（纯代码 SVG 动画、N 个章节/场景、约 X 分钟/分半/秒、fps、分辨率/画幅等模板统计），正文中的同类词不会被动；`status` 与 `verify --level static` 校验清洗后的简介不再以元信息句结尾，并内置清洗规则的单元断言。