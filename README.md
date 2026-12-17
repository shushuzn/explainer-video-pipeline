# explainer-video-pipeline

不依赖视频生成模型的讲解视频制作流程：`script.json` 写清旁白、字幕与节拍 → edge-tts 女声生成旁白与词边界 → 暖纸面 SVG 动画按节拍分段揭示 → 音频按 CodeAudio 格式（`<cosine>` + `<band>`）编码进 SVG → SVG 内嵌解码器还原 PCM → 逐帧渲染、合成 MP4，并导出字幕与 PNG 封面。

## 一条命令跑完全流程

```bash
pip install -r requirements.txt
python3 tools/pipeline.py all
```

已完成的阶段自动跳过，`--force` 忽略缓存重跑，`--jobs N` 控制渲染并行进程数（默认 2）。也可以只跑某一阶段：

| 阶段 | 作用 | 读取 | 产出 |
| --- | --- | --- | --- |
| `audio` | 女声 TTS + 词边界 + 原创配乐/音效 + 字幕 | `script.json` | `build/tts/`、`build/timeline.json`、`build/mix.wav`、`build/voiceover.txt`、`output/subtitles.srt` |
| `tracks` | 把混音编码为 CodeAudio 轨道 | `build/mix.wav`、`build/timeline.json` | `build/tracks/track_*.xml`、`build/tracks/index.json` |
| `svg` | 生成自包含动画 SVG 与语音测试页 | `build/timeline.json`、`build/tracks/`、`src/anim.js`、`src/codeaudio.js` | `src/math_discrepancy.svg`、`src/voice_test.svg` |
| `verify` | 静态 + Chromium DOM 校验，并从 SVG 解码出成片音轨 | `src/*.svg` | `build/svg_audio.wav`、`build/report.json` |
| `render` | 并行逐帧截图（可断点续渲） | `src/math_discrepancy.svg` | `build/frames/frame_%05d.jpg` |
| `mp4` | 帧 + SVG 解码音轨 → MP4 | `build/frames/`、`build/svg_audio.wav` | `output/final.mp4` |
| `covers` | 封面 SVG → PNG | — | `src/cover_16x9.svg`、`src/cover_4x3.svg`、`output/cover*.png` |

成片音轨链路固定为：**主 SVG 内嵌 CodeAudio 轨道 → `build/svg_audio.wav` → FFmpeg 封装 MP4**。

## 目录

```text
explainer-video-pipeline/
├── script.json            # 唯一输入：场景旁白、字幕、beats、caption_mark、配音配置
├── tools/
│   ├── pipeline.py        # 唯一入口：阶段调度、并行渲染、合成、报告
│   ├── audio.py           # 阶段 audio：TTS 旁白 + 配乐音效 + 时间线 + SRT
│   ├── codeaudio.py       # 阶段 tracks：CodeAudio 编码器与轨道/解码库
│   ├── visuals.py         # 阶段 svg：主 SVG + 语音测试页
│   ├── checks.py          # 阶段 verify：静态/DOM 校验 + SVG 音频解码
│   └── covers.py          # 阶段 covers：16:9 / 4:3 PNG 封面
├── src/
│   ├── anim.js            # 手写：13 场景动画与字幕时间轴
│   ├── codeaudio.js       # 手写：CodeAudio 浏览器解码器
│   ├── math_discrepancy.svg / voice_test.svg   # 生成：自包含 SVG（内嵌 13 条轨道）
│   └── cover_16x9.svg / cover_4x3.svg          # 生成：封面源文件
├── build/                 # 全部中间产物（gitignore，可随时重建）
│   ├── tts/               # 逐场景 TTS 缓存（mp3/wav/词边界）
│   ├── mix.wav  timeline.json  voiceover.txt
│   ├── tracks/            # 13 条 CodeAudio 轨道 + index.json
│   ├── frames/            # 渲染帧
│   ├── svg_audio.wav      # 从主 SVG 解码的成片音轨
│   └── report.json
├── output/                # 发布物：final.mp4、cover*.png、subtitles.srt、title_intro.md
├── refs/                  # 参考 SVG，仅作格式对照，不参与成片
├── requirements.txt
└── README.md
```

## 当前成片

| 项目 | 内容 |
| --- | --- |
| 主题 | 图边理想的符号-普通差模（symbolic-ordinary discrepancy module） |
| 时长 / 画幅 | 225.784 秒，1920×1080，24 fps，H.264 + AAC 48 kHz |
| 场景 | 13 个，旁白 `zh-CN-XiaoxiaoNeural` 女声（语速 +2%） |
| 美术 | 暖象牙纸面 + 墨色 + 砖红/钴蓝/赭金/鼠尾草绿；字幕与图形按词边界和 `beats` 分段揭示 |
| 封面 | `output/cover.png`、`output/cover_16x9.png`（1920×1080 PNG）、`output/cover_4x3.png`（1600×1200 PNG） |
| 交付 | `output/final.mp4`、`output/subtitles.srt`、`output/title_intro.md` |

## 音频规格

- 旁白：`edge-tts`，`zh-CN-XiaoxiaoNeural`，逐场景合成并缓存；词级边界用于对齐 `caption_switch`、`beats` 与画面揭示。
- 配乐/音效：`numpy` 原创合成，混音为 48 kHz 立体声 `build/mix.wav`。
- CodeAudio：24 kHz、hop=384（32 ms 窗 / 16 ms 步进）、每帧全局 top-224 系数、每频段至少 16 个强系数、`qmax=63`，profile `mdct-r24000-h384-q63-legacybg`；解码器兼容官方参考件的 q9 配置。
- 主 SVG 与语音测试页均不引用外部音频文件。

## 校验（`pipeline.py verify`）

- 静态：SVG 轨道数 = 13、无外链音频、时间线与 `script.json` 字幕一致、`anim.js` 引用的元素 ID 齐全、SVG 文本不含参考项目名（仅 README 提及）。
- DOM：Chromium 中逐场景断言 active 场景、字幕切换、标签、延迟揭示，以及语音测试页的解码/播放/暂停/重播。
- 解码：从主 SVG 轨道解出 `build/svg_audio.wav`（24 kHz、5,418,816 采样、225.784 秒），与时间线总时长一致后写 `build/report.json`。

## 说明与限制

- 画面与动画参考 Qwen-SVG 公开的纯代码 SVG 表征思路；官方只公开 README、技术报告与演示 SVG/视频，没有公开模型权重、推理代码或公共 API。本项目复用的是 CodeAudio 的 `<cosine>/<band>` 轨道格式与浏览器解码思路，旁白由 edge-tts 女声生成后再编码进 SVG。
- 渲染依赖 Chromium（`/usr/local/bin/chromium`）与 Noto CJK 字体；`tools/visuals.py` 绑定了这条 13 场景数学视频的内容与版式，更换主题需改写 `script.json`、`src/anim.js` 与 `visuals.py` 中的场景绘制。
- 仓库只保存源码与脚本（`script.json`、`tools/`、`src/anim.js`、`src/codeaudio.js`、`refs/`）；`build/` 中间产物、`src/*.svg` 与 `output/` 下的成片/封面/字幕均为生成物，已列入 `.gitignore`，不入库。