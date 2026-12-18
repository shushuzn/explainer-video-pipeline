# explainer-video-pipeline

纯代码讲解视频制作流水线：`script.json` 写清旁白、字幕与节拍 → edge-tts 女声合成旁白与词边界 → 暖纸面 SVG 动画按节拍分段揭示 → 混音按 CodeAudio 格式（`<cosine>` + `<band>`）编码进 SVG → SVG 内嵌解码器还原 PCM → 逐帧渲染并合成 MP4，同时导出字幕与 PNG 封面。仓库内随附一套可直接运行的 11 场景示例脚本。

## 快速开始

```bash
pip install -r requirements.txt
python3 tools/pipeline.py doctor      # 环境自检
python3 tools/pipeline.py all         # audio -> tracks -> svg -> verify -> render -> mp4 -> covers -> meta
python3 tools/pipeline.py preview     # 每场景 3 帧预览图 -> build/preview/
python3 tools/pipeline.py status      # 产物新鲜度与上次各阶段耗时
```

已完成阶段自动跳过，`--force` 忽略缓存；渲染默认按 CPU 核数并行并实时输出进度/ETA；`--only-scenes 2,3` 只渲指定场景；`--with-voice-test` 额外生成语音测试页并跑 full 级校验。各阶段耗时写入 `build/stage_report.json`。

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
| `tracks` | 把混音按场景数编码为 CodeAudio 轨道（24 kHz、hop 384、top-288、qmax 255） | `build/tracks/track_*.xml`、`index.json` |
| `svg` | 生成自包含动画 SVG（暖纸面风格：卡片、公式块、账本条形、底部字幕条） | `src/coverage_law.svg`、可选 `src/voice_test.svg` |
| `verify` | 静态 / Chromium DOM / 分段揭示 / 解码 / SNR ≥ 42 dB | `build/svg_audio.wav` |
| `render` | 无损 PNG 逐帧截图（断点续渲、`.stamp.json` 判定失效） | `build/frames/frame_%05d.png` |
| `mp4` | PNG 帧 + SVG 解码音轨 → x264 crf 16 / medium、BT.709、AAC 192k，ffprobe 断言 | `output/final.mp4` |
| `covers` | 16:9 与 4:3 封面 SVG → PNG，断言 PNG 格式与尺寸 | `output/cover_16x9.png`（1920×1080）、`output/cover_4x3.png`（1600×1200）、`output/cover.png` |
| `meta` | 读取 `activity.title/subtitle/intro`，自动剥离简介末尾的流水线元信息句后直接打印（不写文档） | 终端输出 |

成片音轨链路固定为：**主 SVG 内嵌 CodeAudio 轨道 → `build/svg_audio.wav` → FFmpeg 封装 MP4**。

## 配音与音频（均在 `script.json` 配置）

- 旁白：`edge-tts` 女声逐场景并发合成，词级边界用于对齐 `caption_switch`、`beats` 与画面揭示；`pronunciations` 做发音纠正。
- 响度：按 ITU-R BS.1770 立体声测积分响度，迭代增益落到 −16 LUFS ± 0.05，峰值用 tanh 软限幅至 −1 dBFS 以内。
- 配乐/音效：`numpy` 原创合成；每个场景的 `sfx` 写明类型（whoosh/pop/ding）、触发点（秒偏移或 `beats` 键）与增益。
- CodeAudio：24 kHz、hop=384、全局 top-288、每频段至少 16 强系数、`qmax=255`；SVG 解码重建 SNR 门禁 ≥ 42 dB（示例实测 46.8 dB）。

## 内置示例（11 场景）

| # | 场景 | 内容 |
| --- | --- | --- |
| 0 | 开场 / 守恒律 | 覆盖与干扰能否同时最优：此消彼长，总量守恒 |
| 1 | 00 / 前置知识 | 矩阵、秩、迹与 Frobenius 范数；U、Q、K、H、h；Softmax 逐列平移不变 |
| 2 | 01 / 算子 M | M = UᵀKᵀQU，M̃ = ΠM，Π = I − (1/V)11ᵀ |
| 3 | 02 / 逐列平移 | M → M + 1aᵀ 后 M̃ 不变；覆盖率、干扰变异系数、方差信号比、谱有效秩四个不变量 |
| 4 | 03 / 守恒账本 | 覆盖率上升、干扰下降，账本总量不变 |
| 5 | 04 / 有效秩上界 | eff-rank = (tr)²/‖·‖_F² ≤ min(h, rank(U), V−1) |
| 6 | 05 / 两个瓶颈 | 头维度不足与表示各向异性过强是同一个量 |
| 7 | 06 / 多头不能救 | H 头且 Hh = d，若词表大小 \|Voc\| > d + H，干扰消不掉 |
| 8 | 07 / Sink 收紧 | 每头留一维给 attention sink（h ≥ 2），条件收紧为 V ≤ d |
| 9 | 08 / 推论 | 多头不在摊薄干扰；上限由头数与头维、嵌入秩、词表大小三者平衡决定 |
| 10 | 收束 / 两面 | 覆盖与干扰此消彼长但总量守恒；头维度与表示各向异性是同一条约束的两面 |

## 目录

```text
explainer-video-pipeline/
├── script.json            # 唯一输入：11 场景旁白/字幕/节拍/音效、配音参数、标题简介
├── tools/
│   ├── pipeline.py        # 唯一入口：阶段调度、并行渲染、校验、环境自检
│   ├── audio.py           # 阶段 audio：TTS + 响度 + 配乐音效 + 时间线 + SRT
│   ├── codeaudio.py       # 阶段 tracks：CodeAudio 编码器与轨道库
│   ├── visuals.py         # 阶段 svg：主 SVG 美术与语音测试页
│   ├── checks.py          # 阶段 verify：静态/DOM/分段揭示校验 + 音频解码
│   └── covers.py          # 阶段 covers：16:9 / 4:3 PNG 封面
├── src/
│   ├── anim.js            # 手写：11 场景动画与字幕时间轴
│   ├── codeaudio.js       # 手写：CodeAudio 浏览器解码器
│   ├── coverage_law.svg   # 生成：主 SVG（内嵌 11 条音轨）
│   └── cover_16x9.svg / cover_4x3.svg（生成）
├── skills/explainer-video-pipeline/  # 项目 Skill：任意新主题的通用制作指南
├── build/                 # 中间产物（gitignore，可随时重建）
├── output/                # 发布物（gitignore）：final.mp4、cover*.png、subtitles.srt
├── requirements.txt
└── README.md
```

## 校验内容

- **static**：SVG 轨道数 = 场景数、无外链音频、时间线与 `script.json` 字幕一致、`anim.js` 引用的元素 ID 齐全、SVG 文本不含参考项目名。
- **default**：在 static 基础上跑 Chromium 主 SVG DOM 断言（逐场景 active、字幕切换、标签、按 `beats` 的延迟揭示），解码音轨并断言时长一致、相对原始混音 SNR ≥ 42 dB。
- **full**：再加语音测试页的解码/播放/暂停/重播断言（需先 `svg --with-voice-test`）。
- **mp4 / covers**：产出后用 ffprobe / Pillow 断言规格，不合规直接失败。

## 标题、简介与封面

- 标题与简介：不写文档，`python3 tools/pipeline.py meta` 直接从 `script.json` 的 `activity.title/subtitle/intro` 打印。简介只保留内容本身：`intro` 可保留完整草稿，流水线自动剥离末尾连续的元信息句（纯代码 SVG 动画、章节/场景数、时长、fps、分辨率等），正文不受影响，`verify --level static` 会校验该规则。
- 封面：`output/cover_16x9.png`（PNG，1920×1080）、`output/cover_4x3.png`（PNG，1600×1200），`output/cover.png` 与 16:9 同源；封面只用 PNG，不用 JPG。
- 成片：`output/final.mp4`（H.264 1920×1080 24 fps + AAC 48 kHz 192k，约 12.0 MB / 206.6 秒）。

## 说明与限制

- 渲染依赖 Chromium（`/usr/local/bin/chromium`）与 Noto CJK 字体；`tools/visuals.py` 按内置示例的 11 个场景编写版式，换新主题时改写 `script.json`、`src/anim.js`、`tools/visuals.py`、`tools/covers.py` 及校验中的场景断言即可（详见 `skills/explainer-video-pipeline/SKILL.md`）。
- 仓库只保存源码与脚本；`build/`、`src/*.svg`、`output/` 下的生成物均已列入 `.gitignore`，不入库。
