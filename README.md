# explainer-video-pipeline

不依赖视频生成模型的讲解视频制作流程：用一份 `script.json` 写清旁白、字幕与节拍，由 `edge-tts` 女声生成旁白与词边界时间线，驱动暖纸面 SVG 动画；音频按 CodeAudio 格式（`<cosine>` 系数 + `<band>` 包络）编码进 SVG，由 SVG 内嵌解码器还原为 PCM，再逐帧渲染、合成 MP4，并导出字幕、PNG 封面与校验结果。

## 流程

```text
script.json
  │
  ├─ tools/generate_audio.py    → 女声 TTS + 词边界 + 原创配乐/音效
  │                               audio/mix.wav、audio/timeline.json、output/subtitles.srt
  ├─ tools/codeaudio.py         → 把混音编码为 13 条 CodeAudio 轨道（audio/codeaudio/）
  ├─ tools/build_svg.py         → 自包含动画 SVG（src/math_discrepancy.svg）
  ├─ tools/build_voice_test.py  → 内嵌语音测试页（src/voice_test.svg）
  ├─ tools/extract_svg_audio.py → 从主 SVG 解码音轨（output/svg_audio.wav）
  ├─ tools/check_project.py     → 静态断言 + Chromium DOM 校验
  ├─ tools/render_frames.py     → Playwright 逐帧截图（frames/）
  ├─ ffmpeg                     → frames + output/svg_audio.wav → output/final.mp4
  └─ tools/render_covers.py     → 16:9 / 4:3 PNG 封面
```

成片音轨链路固定为：**主 SVG 内嵌 CodeAudio 轨道 → `extract_svg_audio.py` → `output/svg_audio.wav` → FFmpeg 封装 MP4**。`audio/mix.wav` 只是编码器预处理素材，不直接进入最终 MP4。

## 当前成片

| 项目 | 内容 |
| --- | --- |
| 主题 | 图边理想的符号-普通差模（symbolic-ordinary discrepancy module） |
| 时长 / 画幅 | 225.784 秒，1920×1080，24 fps，H.264 + AAC 48 kHz |
| 场景 | 13 个，旁白为 `zh-CN-XiaoxiaoNeural` 女声（语速 +2%） |
| 美术 | 暖象牙纸面 + 墨色 + 砖红/钴蓝/赭金/鼠尾草绿；字幕与图形按词边界和 `beats` 分段揭示 |
| 封面 | `output/cover.png`、`output/cover_16x9.png`（1920×1080 PNG）、`output/cover_4x3.png`（1600×1200 PNG） |
| 交付 | `output/final.mp4`、`output/subtitles.srt`、`output/title_intro.md` |

## 配音与音频

- 旁白：`edge-tts`，`zh-CN-XiaoxiaoNeural`，逐场景生成并缓存 `scene_*.mp3/.wav`，词级边界用于对齐 `caption_switch`、`beats` 与画面揭示。
- 配乐/音效：`numpy` 原创合成，混音到 48 kHz 立体声 `audio/mix.wav`。
- CodeAudio 参数：24 kHz、hop=384（32 ms 窗 / 16 ms 步进）、每帧全局 top-224 系数、每频段至少保留 16 个强系数、`qmax=63`，profile `mdct-r24000-h384-q63-legacybg`。
- 轨道：13 条，约 13.25 MB，Python 侧重建 SNR 约 32.17–33.17 dB；`src/codeaudio.js` 解码器同时兼容官方参考件的 q9 配置。
- 主 SVG 与 `src/voice_test.svg` 均不引用外部音频文件。

## 目录

```text
explainer-video-pipeline/
├── script.json                 # 场景旁白、字幕、beats、caption_mark、配音配置
├── src/
│   ├── anim.js                 # 时间轴、字幕切换与分段揭示
│   ├── codeaudio.js            # CodeAudio 浏览器解码器（window.CodeAudio）
│   ├── math_discrepancy.svg    # 单文件动画 SVG（内嵌 13 条 CodeAudio）
│   ├── voice_test.svg          # 浏览器播放内嵌语音的测试页
│   └── cover_16x9.svg / cover_4x3.svg
├── tools/
│   ├── generate_audio.py       # 旁白 + 词边界 + 配乐 + timeline + SRT
│   ├── codeaudio.py            # CodeAudio MDCT 编码器
│   ├── build_svg.py            # 生成主 SVG 动画
│   ├── build_voice_test.py     # 生成内嵌语音测试页
│   ├── extract_svg_audio.py    # 从主 SVG 解码 PCM 到 WAV
│   ├── check_project.py        # SVG/时间线/字幕/轨道/DOM 校验
│   ├── render_frames.py        # 逐帧渲染
│   └── render_covers.py        # 导出 16:9 / 4:3 PNG 封面
├── audio/
│   ├── timeline.json           # 场景起止、词边界、caption_switch、beats
│   ├── voiceover.txt           # 旁白文本
│   └── codeaudio/              # index.json + track_00.xml … track_12.xml
├── refs/                       # 参考 SVG，仅作结构参考，不参与成片
├── output/                     # 成片、封面、字幕、标题简介
└── frames/ preview/            # 渲染中间产物（不入库）
```

## 重新生成

环境：Python 3.12、`numpy`、`playwright`、`Pillow`、`ffmpeg`、Chromium（`/usr/local/bin/chromium`）、Noto Sans/Serif CJK 中文字体。

```bash
pip install -r requirements.txt

# 1. 旁白、词边界时间线、配乐、字幕
python3 tools/generate_audio.py

# 2. 编码轨道，重建主 SVG 与语音测试页
python3 tools/codeaudio.py --force
python3 tools/build_svg.py
python3 tools/build_voice_test.py

# 3. 从主 SVG 解码成片音轨
python3 tools/extract_svg_audio.py

# 4. 静态 + DOM 校验（输出 {"status": "ok", "scenes": 13}）
python3 tools/check_project.py

# 5. 预览与逐帧渲染（建议分片）
python3 tools/render_frames.py --preview
python3 tools/render_frames.py --start 0 --end 400   # 继续到 5400–5419

# 6. 合成 MP4（音轨来自 output/svg_audio.wav）
ffmpeg -y -framerate 24 -i frames/frame_%05d.jpg -i output/svg_audio.wav \
  -c:v libx264 -preset veryfast -crf 19 -pix_fmt yuv420p \
  -c:a aac -b:a 192k -ar 48000 -ac 2 -shortest -movflags +faststart \
  -metadata title="符号-普通差模：图边理想的一次图论解剖" \
  -metadata comment="纯代码 SVG 动画 · SVG 内嵌语音轨解码 · 原创合成配乐 · FFmpeg 编码" \
  output/final.mp4

# 7. 导出 16:9 / 4:3 PNG 封面
python3 tools/render_covers.py
```

`frames/`、`preview/`、`audio/scene_*`、`audio/mix.wav`、`output/svg_audio.wav` 均被 `.gitignore` 排除，不属于发布源码。

## 说明与限制

- 画面、旁白、字幕、封面、SVG 源码与 MP4 metadata 不包含参考项目名称；参考项目说明仅记录在 README。
- 画面与动画参考 Qwen-SVG 公开的纯代码 SVG 表征思路。官方目前只公开 README、技术报告与演示 SVG/视频，没有公开模型权重、推理代码或公共 API；本项目复用的是 CodeAudio 的 `<cosine>/<band>` 轨道格式与浏览器解码思路，旁白由 edge-tts 女声生成后再编码进 SVG。
- CodeAudio 当前使用 24 kHz / q63 高精度配置，重建 SNR 约 32 dB；主 SVG 与测试页合计约 13.4 MB，渲染依赖 Chromium。
- `tools/build_svg.py` 绑定了这条 13 场景数学视频的内容与版式；更换主题需改写 `script.json`、`src/anim.js` 与 `build_svg.py` 中的场景绘制。