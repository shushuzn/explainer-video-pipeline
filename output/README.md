# 输出目录说明

这里只放发布产物，由 `python3 tools/pipeline.py all` 生成：

| 文件 | 说明 |
| --- | --- |
| `final.mp4` | 最终成片；音轨来自主 SVG 内嵌 CodeAudio 轨道解码。 |
| `cover.png` | 16:9 封面，1920×1080 PNG。 |
| `cover_16x9.png` | 16:9 封面，1920×1080 PNG。 |
| `cover_4x3.png` | 4:3 封面，1600×1200 PNG。 |
| `subtitles.srt` | 外挂字幕文件。 |

投稿用的标题与简介不落文档，由 `python3 tools/pipeline.py meta` 直接打印到终端（来源：`script.json` 的 `activity`）。

中间产物（TTS 缓存、混音、轨道、渲染帧、从 SVG 解码出的音轨）都在 `build/` 下，不随仓库提交。

音频链路：主 SVG 内嵌轨道 → `build/svg_audio.wav` → FFmpeg → `output/final.mp4`；`build/mix.wav` 只是编码器预处理素材，不进入最终 MP4 混音命令。