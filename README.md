# explainer-video-pipeline

不依赖视频生成模型的讲解视频制作流程：`script.json` 写清旁白、字幕与节拍 → edge-tts 女声生成旁白与词边界 → 暖纸面 SVG 动画按节拍分段揭示 → 音频按 CodeAudio 格式（`<cosine>` + `<band>`）编码进 SVG → SVG 内嵌解码器还原 PCM → 逐帧渲染、合成 MP4，并导出字幕、PNG 封面与标题简介。

## 一条命令跑完全流程

```bash
pip install -r requirements.txt
python3 tools/pipeline.py doctor      # 先做一次环境自检
python3 tools/pipeline.py all         # audio -> tracks -> svg -> verify -> render -> mp4 -> covers -> meta
```

已完成的阶段自动跳过，`--force` 忽略缓存重跑；渲染默认按 CPU 核数并行并实时输出进度/ETA，可用 `--jobs N` 覆盖；`--only-scenes 2,3` 只渲指定场景，`--with-voice-test` 额外生成语音测试页并跑 full 级校验。每个阶段的耗时与结果写入 `build/stage_report.json`。

### 常用快捷命令

```bash
python3 tools/pipeline.py sample --scene 1        # 秒级试音：单场景 TTS -> CodeAudio -> SVG 解码 -> WAV
python3 tools/pipeline.py sample --scenes 0,3,12  # 多场景一次试听（拼接成一条）
python3 tools/pipeline.py sample --scene 1 --voice zh-CN-XiaoyiNeural --rate=-6% --pitch=-4Hz
python3 tools/pipeline.py sample --scene 1 --mix  # 听成片混音：旁白+配乐+音效+响度归一（立体声 48 kHz，约 1 秒）
python3 tools/pipeline.py preview                 # 每场景 3 帧预览图 -> build/preview/（约 5 秒）
python3 tools/pipeline.py status                  # 一眼看清各产物是否最新、上次各阶段耗时
python3 tools/pipeline.py verify --level static   # 秒级静态校验（约 3 秒）
python3 tools/pipeline.py verify                  # 默认：静态 + 主 SVG DOM + 解码 + SNR 门禁（约 19 秒）
python3 tools/pipeline.py verify --level full     # 再加语音测试页播放/暂停/重播（约 28 秒）
python3 tools/pipeline.py render --only-scenes 0 --force
```

`sample` 实测：单场景首次约 3 秒、缓存命中约 1.5 秒、两场景拼接约 2 秒、`--mix` 约 0.8 秒。默认链路走 CodeAudio 编解码（验证 SVG 音轨）；加 `--mix` 则直接走成片混音（配乐、场景音效、响度归一），用来判断最终听感。TTS 缓存按 `sha1(音色|语速|音调|音量|文本)` 命名在 `build/tts/`，换音色不会冲突；`audio` 阶段 14 段并发合成约 9 秒。

**增量与失效**：`render` 完成后写入 `build/frames/.stamp.json`（SVG 哈希 + 总时长 + 帧率 + 中间帧格式）；重新生成 SVG 或改脚本后再次 `render` 会自动判定旧帧失效并整批重渲，未变则秒跳过。`mp4` 阶段若 `output/final.mp4` 比音轨和帧都新且 ffprobe 时长与时间线一致也会跳过，否则自动重建；`status` 逐项标出 ok / STALE。

## 阶段一览

| 阶段 | 作用 | 读取 | 产出 |
| --- | --- | --- | --- |
| `audio` | 女声 TTS（并发+缓存）+ 词边界 + 原创配乐/音效 + 响度归一 + 字幕 | `script.json` | `build/tts/`、`build/timeline.json`、`build/mix.wav`、`build/voiceover.txt`、`output/subtitles.srt` |
| `tracks` | 把混音编码为 14 条 CodeAudio 轨道 | `build/mix.wav`、`build/timeline.json` | `build/tracks/track_*.xml`、`index.json` |
| `svg` | 生成自包含动画 SVG（`--with-voice-test` 时再生成语音测试页） | `build/timeline.json`、`build/tracks/`、`src/anim.js`、`src/codeaudio.js` | `src/math_discrepancy.svg`、可选 `src/voice_test.svg` |
| `verify` | 静态 / DOM / 解码校验 | `src/*.svg` | `build/svg_audio.wav`、`build/stage_report.json` |
| `render` | 并行逐帧截图（CDP 直截无损 PNG、断点续渲、进度/ETA、可按场景、`.stamp.json` 校验新鲜度；2 核实测全片 7.8 分钟、帧约 5.2 GB） | `src/math_discrepancy.svg` | `build/frames/frame_%05d.png` |
| `mp4` | PNG 帧 + SVG 解码音轨 → x264 `crf 16 / preset medium`、BT.709 标记、AAC 192k（已是最新则跳过），用 ffprobe 断言分辨率/帧率/音轨/时长 | `build/frames/`、`build/svg_audio.wav` | `output/final.mp4` |
| `covers` | 封面 SVG → PNG，并断言 PNG 格式与尺寸 | — | `src/cover_*.svg`、`output/cover*.png` |
| `meta` | 从 `script.json` 的 `activity.title/subtitle/intro/tags` 与时间线生成标题简介 | `script.json`、`build/timeline.json` | `output/title_intro.md` |
| `preview` | 每场景 3 帧抽检 | `src/math_discrepancy.svg` | `build/preview/*.jpg` |
| `doctor` | 环境自检（依赖、ffmpeg、Chromium、Noto CJK 字体、edge-tts） | — | 终端报告 |
| `status` | 产物清单与新鲜度（ok / STALE）、上次各阶段耗时 | — | 终端报告 |

成片音轨链路固定为：**主 SVG 内嵌 CodeAudio 轨道 → `build/svg_audio.wav` → FFmpeg 封装 MP4**。

## 配音与音频（均在 `script.json` 配置）

```jsonc
{
  "video": {
    "voice": "zh-CN-XiaoxiaoNeural",   // 音色
    "voice_rate": "-4%",               // 语速
    "voice_pitch": "+0Hz",             // 音调
    "voice_volume": "+0%",             // 音量
    "tts_timeout": 30,                 // 单场景 TTS 超时（秒），失败重试 5 次并报出场景号
    "audio": {
      "target_lufs": -16.0,            // 混音响度目标（BS.1770 积分响度）
      "peak_dbfs": -1.0,               // 峰值上限（tanh 软限幅）
      "bgm": true, "bgm_gain": 0.30,   // 配乐开关与增益
      "sfx": true, "sfx_gain": 0.5     // 音效开关与总增益
    }
  },
  "pronunciations": { "D_t": "D 下标 t", "I(G):": "I G" },   // 发音纠正表，TTS 前替换
  "scenes": [ { "id": "...", "voice": "旁白文本", "sfx": [ {"kind": "pop", "at": "modules", "gain": 0.55} ],
                "tts_voice": "可选：场景级音色覆盖", "tts_rate": "可选：场景级语速覆盖" } ]
}
```

- 旁白：`edge-tts` 逐场景并发合成，词级边界用于对齐 `caption_switch`、`beats` 与画面揭示。
- 响度：按 ITU-R BS.1770 对**立体声**混音测积分响度（双声道能量相加），迭代增益直到落到 `target_lufs ± 0.05 LU`，超过 `peak_dbfs` 时用 tanh 软限幅；当前实测 −16.02 LUFS、峰值 −3.21 dBFS，`audio` 阶段输出 `lufs_raw / lufs_final / peak_dbfs`。
- 配乐/音效：`numpy` 原创合成；每个场景的 `sfx` 列表写清音效类型、触发点（秒偏移或 `beats` 键名）与增益，不再写死在代码里。
- CodeAudio：24 kHz、hop=384（32 ms 窗 / 16 ms 步进）、全局 top-288 系数、每频段至少 16 强系数、`qmax=255`，profile `mdct-r24000-h384-q255-legacybg`；14 条约 20.0 MB（SVG 约 20.2 MB），SVG 解码重建 SNR 实测 47.0 dB（此前 `top-224 / qmax 63 / 增益四舍五入` 只有 32.5 dB，其中增益向下取整会让每帧峰值系数被削、单这一项就损失约 8 dB）。

## 目录

```text
explainer-video-pipeline/
├── script.json            # 唯一输入：场景、配音参数、发音表、配乐/音效、响度目标
├── tools/
│   ├── pipeline.py        # 唯一入口：阶段调度、并行渲染+进度、校验、环境自检
│   ├── audio.py           # 阶段 audio：TTS + 响度 + 配乐音效 + 时间线 + SRT
│   ├── codeaudio.py       # 阶段 tracks：CodeAudio 编码器与轨道/解码库
│   ├── visuals.py         # 阶段 svg：主 SVG（可选语音测试页）
│   ├── checks.py          # 阶段 verify：静态/DOM 校验 + SVG 音频解码
│   └── covers.py          # 阶段 covers：16:9 / 4:3 PNG 封面
├── src/
│   ├── anim.js            # 手写：14 场景动画与字幕时间轴（含前置知识）
│   ├── codeaudio.js       # 手写：CodeAudio 浏览器解码器
│   ├── math_discrepancy.svg（生成，内嵌 14 条轨道）
│   └── cover_16x9.svg / cover_4x3.svg（生成）
├── build/                 # 中间产物（gitignore，可随时重建）
│   ├── tts/               # 内容哈希命名的 TTS 缓存
│   ├── mix.wav  timeline.json  voiceover.txt
│   ├── tracks/            # 14 条 CodeAudio 轨道 + index.json
│   ├── sample/            # 试音产物（sample.wav、sample.svg）
│   ├── preview/           # 每场景 3 帧预览
│   ├── frames/            # 渲染帧
│   ├── svg_audio.wav      # 从主 SVG 解码的成片音轨
│   └── stage_report.json  # 各阶段耗时与结果
├── output/                # 发布物（gitignore）：final.mp4、cover*.png、subtitles.srt、title_intro.md
├── refs/                  # 参考 SVG，仅作格式对照，不参与成片
├── requirements.txt
└── README.md
```

## 校验内容

- **static（约 3 秒）**：SVG 轨道数 = 场景数（当前 14）、无外链音频、时间线与 `script.json` 字幕一致、`anim.js` 引用的元素 ID 齐全、SVG 文本不含参考项目名（仅 README 提及）。
- **default（约 19 秒）**：在 static 基础上跑 Chromium 主 SVG DOM 断言（逐场景 active、字幕切换、标签、按 `beats` 的延迟揭示）并把轨道解码成 `build/svg_audio.wav`，断言解码时长 = 时间线总时长，且解码音轨相对原始混音的 **SNR ≥ 42 dB**（质量门禁，当前 47.0 dB）。
- **full（约 28 秒）**：再加语音测试页的解码/播放/暂停/重播断言（需先 `svg --with-voice-test`）。
- **mp4 / covers**：各自产出后立即用 ffprobe / Pillow 断言规格，不合规直接失败。

## 成片画质（当前实测）

| 项目 | 数值 |
| --- | --- |
| 中间帧 | 无损 PNG 1920×1080（不再经 JPEG 有损中转） |
| 视频编码 | H.264 `crf 16 / preset medium`，yuv420p，BT.709 标记，24 fps |
| 成片相对无损帧 | PSNR 平均 **55.50 dB**（最低 48.22）、SSIM **0.9987** |
| 成片音轨 | SVG CodeAudio 解码 SNR **46.98 dB**；AAC 192 kbps / 48 kHz / 立体声 |
| 成片响度 | −16.0 LUFS（EBU R128 实测），真峰值 −3.1 dBFS |
| 成片体积 / 时长 | 16.0 MB / 260.7 秒、14 个场景（含 00 前置知识；旧版 10.1 MB，PSNR 44.6 dB、SSIM 0.9912、音频 SNR 32.5 dB） |

## 说明与限制

- 画面与动画参考 Qwen-SVG 公开的纯代码 SVG 表征思路；官方只公开 README、技术报告与演示 SVG/视频，没有公开模型权重、推理代码或公共 API。本项目复用的是 CodeAudio 的 `<cosine>/<band>` 轨道格式与浏览器解码思路，旁白由 edge-tts 女声生成后再编码进 SVG。
- 渲染依赖 Chromium（`/usr/local/bin/chromium`）与 Noto CJK 字体；`tools/visuals.py` 绑定了这条 14 场景数学视频（开场 → 前置知识 → 11 节正文 → 收束）的内容与版式，更换主题需改写 `script.json`、`src/anim.js` 与 `visuals.py` 中的场景绘制。
- 仓库只保存源码与脚本（`script.json`、`tools/`、`src/anim.js`、`src/codeaudio.js`、`refs/`）；`build/`、`src/*.svg` 与 `output/` 下的产物均为生成物，已列入 `.gitignore`。
## 多视频工程

- `videos/<slug>/`：每个主题一个独立子工程（含各自的 `script.json`、`tools/`、`src/`、`README.md`），与根工程共用同一套流水线；根工程保留 14 场景数学视频《符号-普通差模》。
- `skills/explainer-video-pipeline/`：项目 Skill，说明如何用本仓库流水线制作任意新主题视频。
