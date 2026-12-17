# explainer-video-pipeline

不依赖视频生成模型的视频制作流程：一份 `script.json` 脚本，生成中文旁白与词边界时间线，驱动暖纸面 SVG 动画，把语音编码进 SVG 的 CodeAudio 轨道，再逐帧渲染、合成 MP4，并输出字幕、PNG 封面和自动校验结果。

## 流程

```text
script.json
  │
  ├─ tools/generate_audio.py   → 女声 TTS、词边界、原创配乐/音效、
  │                              audio/mix.wav、audio/timeline.json、output/subtitles.srt
  ├─ tools/codeaudio.py        → 把混音编码为 13 条内嵌 CodeAudio 轨道（audio/codeaudio/）
  ├─ tools/build_svg.py        → 暖纸面单文件动画 SVG（src/math_discrepancy.svg）
  ├─ tools/build_voice_test.py → 浏览器内嵌语音测试页（src/voice_test.svg）
  ├─ tools/extract_svg_audio.py→ 从主 SVG 解码音轨（output/svg_audio.wav）
  ├─ tools/check_project.py    → 静态断言 + Chromium DOM 校验
  ├─ tools/render_frames.py    → Playwright 逐帧截图（frames/）
  ├─ ffmpeg                    → frames + output/svg_audio.wav → output/final.mp4
  └─ tools/render_covers.py    → 16:9 与 4:3 PNG 封面
```

最终成片音轨链路固定为：**主 SVG 内嵌 CodeAudio 轨道 → `tools/extract_svg_audio.py` → `output/svg_audio.wav` → FFmpeg 封装 MP4**。`audio/mix.wav` 只是编码器预处理素材，不直接进入最终 MP4。

## 当前示例视频

- 主题：图边理想的符号-普通差模（symbolic-ordinary discrepancy module）
- 时长：225.784 秒
- 画幅 / 帧率：1920×1080，24 fps
- 编码：H.264 + AAC 48 kHz 立体声
- 场景：13 个，旁白为 `zh-CN-XiaoxiaoNeural` 女声
- 动画：暖象牙纸面 + 墨色 + 砖红/钴蓝/赭金/鼠尾草绿；字幕和图形按旁白词边界与 `beats` 分段揭示
- 封面：`output/cover.png`、`output/cover_16x9.png`（1920×1080 PNG）、`output/cover_4x3.png`（1600×1200 PNG）
- 成片：`output/final.mp4`
- 字幕：`output/subtitles.srt`（画面底部烧录，另附外挂字幕）
- 标题与简介：`output/title_intro.md`

## 目录结构

```text
explainer-video-pipeline/
├── script.json                 # 脚本、场景旁白、字幕、beats、caption_mark
├── src/
│   ├── anim.js                 # 时间轴、字幕切换与分段揭示
│   ├── codeaudio.js            # CodeAudio 浏览器解码器（window.CodeAudio）
│   ├── math_discrepancy.svg    # 单文件动画 SVG（内嵌 13 条 CodeAudio）
│   ├── voice_test.svg          # 浏览器播放内嵌语音的测试页
│   ├── cover_16x9.svg          # 16:9 封面源
│   └── cover_4x3.svg           # 4:3 封面源
├── tools/
│   ├── generate_audio.py       # 旁白 + 词边界 + 配乐 + timeline + SRT
│   ├── codeaudio.py            # CodeAudio MDCT 编码器
│   ├── build_svg.py            # 生成主 SVG 动画
│   ├── build_voice_test.py     # 生成内嵌语音测试页
│   ├── extract_svg_audio.py    # 从主 SVG 解码 PCM 到 WAV
│   ├── check_project.py        # SVG/时间线/字幕/轨道/DOM 校验
│   ├── render_frames.py        # 逐帧渲染（--preview / --start / --end）
│   └── render_covers.py        # 导出 16:9 与 4:3 PNG 封面
├── audio/
│   ├── timeline.json           # 场景起止、词边界、caption_switch、beats
│   ├── voiceover.txt           # 旁白文本
│   └── codeaudio/              # index.json + track_00.xml … track_12.xml
├── refs/                       # 参考 SVG，仅作结构参考，不参与成片
├── output/
│   ├── final.mp4
│   ├── cover.png / cover_16x9.png / cover_4x3.png
│   ├── subtitles.srt
│   ├── title_intro.md
│   └── README.md               # 发布产物与中间产物说明
└── frames/ preview/            # 渲染中间产物（不入库）
```

## 音频与 CodeAudio 参数

- 旁白：`edge-tts`，`zh-CN-XiaoxiaoNeural`，语速 +2%，逐场景生成并缓存 `scene_*.mp3/.wav`
- 配乐/音效：`numpy` 原创合成，混音到 48 kHz 立体声 `audio/mix.wav`
- CodeAudio：24 kHz、hop=384（32 ms 窗 / 16 ms 步进）、每帧全局 top-224 系数、每个频段至少保留 16 个强系数，qmax=63 平方门限量化为 `mdct-r24000-h384-q63-legacybg`
- 轨道：13 条，总字节约 13.25 MB，Python 侧重建 SNR 约 32.17–33.17 dB；解码器同时兼容官方参考件的 q9 配置
- `src/voice_test.svg`：Web Audio API 播放解码结果；主 SVG 与测试页均不引用外部音频文件

## 重新生成

环境：Python 3.12、`numpy`、`playwright`、`Pillow`、`ffmpeg`、Chromium（`/usr/local/bin/chromium`）、Noto Sans/Serif CJK 中文字体。

```bash
cd /home/user/Doubao/chats/38460991647723266/explainer-video-pipeline
pip install -r requirements.txt

# 1. 生成旁白、词边界时间线、配乐、字幕
python3 tools/generate_audio.py

# 2. 编码 CodeAudio 轨道，重建主 SVG 与语音测试页
python3 tools/codeaudio.py --force
python3 tools/build_svg.py
python3 tools/build_voice_test.py

# 3. 从主 SVG 解码成片音轨
python3 tools/extract_svg_audio.py

# 4. 静态 + DOM 校验
python3 tools/check_project.py

# 5. 预览与逐帧渲染（建议分片，每段约 400 帧）
python3 tools/render_frames.py --preview
python3 tools/render_frames.py --start 0 --end 400
# ... 继续直到 --start 5400 --end 5419

# 6. 合成 MP4（音轨来自 SVG 解码，不是 audio/mix.wav）
ffmpeg -y -framerate 24 -i frames/frame_%05d.jpg -i output/svg_audio.wav \
  -c:v libx264 -preset veryfast -crf 19 -pix_fmt yuv420p \
  -c:a aac -b:a 192k -ar 48000 -ac 2 -shortest -movflags +faststart \
  -metadata title="符号-普通差模：图边理想的一次图论解剖" \
  -metadata comment="纯代码 SVG 动画 · SVG 内嵌语音轨解码 · 原创合成配乐 · FFmpeg 编码" \
  output/final.mp4

# 7. 重新导出 16:9 / 4:3 封面
python3 tools/render_covers.py
```

`tools/check_project.py` 通过标准输出 `{"status": "ok", "scenes": 13}`；`frames/`、`preview/`、`audio/scene_*`、`audio/mix.wav`、`output/svg_audio.wav`、`output/final_svg_voice.mp4` 均被 `.gitignore` 排除，不属于发布源码。

## 说明与限制

- 画面、旁白、字幕、封面、SVG 源码与 MP4 metadata 不包含参考项目名称；参考项目说明仅记录在 README。
- 画面与动画参考 Qwen-SVG 公开的纯代码 SVG 表征思路。官方目前只公开了 README、技术报告与演示 SVG/视频，没有公开模型权重、推理代码或公共 API，因此不存在本项目可调用或复现的“Qwen-SVG 模型”；官方演示里的叮当猫声音只是作者展示的样例，不是本项目能生成的音色。本项目实际复用的是 CodeAudio 的 `<cosine>/<band>` 轨道格式与浏览器解码思路，旁白由 TTS 生成后再编码进 SVG，为固定女声。
- CodeAudio 当前使用 24 kHz / q63 高精度配置，重建 SNR 约 32 dB；解码器仍兼容官方 q9 文件。当前实现需要 Chromium 渲染，主 SVG 与测试页约 13.4 MB。
- `tools/build_svg.py` 当前绑定了这条 13 场景数学视频的内容与版式；更换主题需要改写 `script.json`、`src/anim.js` 和 `build_svg.py` 中的场景绘制。