# explainer-video-pipeline

纯代码讲解视频制作流水线：`script.json` 写清旁白、字幕与节拍 → edge-tts 女声合成旁白与词边界 → 暖纸面 SVG 动画按节拍分段揭示 → 混音按 CodeAudio 格式（`<cosine>` + `<band>`）编码进 SVG → SVG 内嵌解码器还原 PCM → 逐帧渲染并合成 MP4，同时导出字幕与 PNG 封面。

## 快速开始

```bash
pip install -r requirements.txt
python3 tools/pipeline.py doctor      # 环境自检
python3 tools/pipeline.py all         # audio -> tracks -> svg -> verify -> render -> mp4 -> covers -> meta
python3 tools/pipeline.py preview     # 每场景 3 帧预览图 -> build/preview/
python3 tools/pipeline.py status      # 产物新鲜度与上次各阶段耗时
```

已完成阶段自动跳过，`--force` 忽略缓存；渲染默认按 CPU 核数并行并输出进度/ETA；`--only-scenes 2,3` 只渲指定场景；`--with-voice-test` 额外生成语音测试页并跑 full 级校验。各阶段耗时写入 `build/stage_report.json`。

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
| `svg` | 生成自包含动画 SVG（暖纸面风格：卡片、公式块、条形账本、底部字幕条） | 主 SVG（`src/<topic>.svg`）、可选 `src/voice_test.svg` |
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
- CodeAudio：24 kHz、hop=384、全局 top-288、每频段至少 16 强系数、`qmax=255`；SVG 解码重建 SNR 门禁 ≥ 42 dB。

## 场景模板（script.json 结构）

每个场景对应 `video.scenes` 里的一项，按主题选用、增删或重排：

| 模板位 | id / label 示例 | 作用 | 画面模板 |
| --- | --- | --- | --- |
| 开场 | `title` / 开场 / 主题 | 用问题或结论定调，给出核心命题 | 大标题 + 核心公式框 + 示意主图 + 徽章 |
| 前置知识 | `prereq` / 00 / 前置知识 | 补齐 2–3 块必要概念 | 2–3 张概念卡（要点列表） |
| 定义 | `define` / 01 / 定义与对象 | 给出主角对象与公式 | 左公式卡 + 右结构/维度拆解 |
| 性质 | `property` / 02 / 关键性质 | 3–4 条并列结论 | 左侧推导框 + 右侧编号卡片列表 |
| 可视化 | `visual` / 03 / 直觉与图示 | 把抽象关系画成直觉图 | 条形账本 / 柱状谱 / 对比条 |
| 量化 | `bound` / 04 / 界与估计 | 公式化指标与上下界 | 公式卡 + 分条条件 + 结论条 |
| 对比/统一 | `compare` / 05 / 两个视角 | 建立概念之间的等价或联系 | 左右双栏对照 + 底部结论条 |
| 反例/条件 | `case` / 06 / 条件与反例 | 给出失效边界或收紧条件 | 左侧示意 + 右侧条件结论 |
| 推论 | `corollary` / 07 / 推论 | 收束出可操作结论 | 左侧大字结论 + 右侧要点 |
| 收束 | `closing` / 收束 / 要点 | 一句话总结 + 要点回扣 | 标题句 + 要点流程卡 + 徽章 |

场景字段：`id, label, voice, captions[2], caption_mark, duration_pad, beats{键: 旁白子串}, sfx[{kind, at, gain}]`；`beats` 的值与 `caption_mark` 必须是 `voice` 的子串，`sfx.at` 可为秒偏移或 beats 键名。

## 目录

```text
explainer-video-pipeline/
├── script.json            # 唯一输入：场景旁白/字幕/节拍/音效、配音参数、标题简介
├── tools/
│   ├── pipeline.py        # 唯一入口：阶段调度、并行渲染、校验、环境自检
│   ├── audio.py           # 阶段 audio：TTS + 响度 + 配乐音效 + 时间线 + SRT
│   ├── codeaudio.py       # 阶段 tracks：CodeAudio 编码器与轨道库
│   ├── visuals.py         # 阶段 svg：主 SVG 美术与语音测试页
│   ├── checks.py          # 阶段 verify：静态/DOM/分段揭示校验 + 音频解码
│   └── covers.py          # 阶段 covers：16:9 / 4:3 PNG 封面
├── src/
│   ├── anim.js            # 手写：场景动画与字幕时间轴
│   ├── codeaudio.js       # 手写：CodeAudio 浏览器解码器
│   └── 主 SVG / 封面 SVG（生成物，不入库）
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
- 成片：`output/final.mp4`（H.264、1920×1080、24 fps，AAC 48 kHz 192k）。

## 说明与限制

- 渲染依赖 Chromium（`/usr/local/bin/chromium`）与 Noto CJK 字体；`tools/visuals.py` 与 `src/anim.js` 按 `script.json` 的场景版式编写，换新主题时改写这两个文件、`tools/covers.py` 与校验中的场景断言即可（详见 `skills/explainer-video-pipeline/SKILL.md`）。
- 仓库只保存源码与脚本；`build/`、`src/*.svg`、`output/` 下的生成物均已列入 `.gitignore`，不入库。
