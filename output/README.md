# 输出目录说明

## 发布产物（保留）

| 文件 | 说明 |
| --- | --- |
| `final.mp4` | 最终成片；音轨来自主 SVG 内嵌 CodeAudio 轨道解码。 |
| `cover.png` | 16:9 封面，1920×1080 PNG。 |
| `cover_16x9.png` | 16:9 封面副本，1920×1080 PNG。 |
| `cover_4x3.png` | 4:3 封面，1600×1200 PNG。 |
| `subtitles.srt` | 外挂字幕文件。 |
| `title_intro.md` | 投稿标题、简介与标签草稿。 |

## 中间产物（不提交仓库）

| 文件 | 说明 |
| --- | --- |
| `svg_audio.wav` | 从主 SVG CodeAudio 轨道临时解码出的音轨，用于封装 MP4；不直接作为发布音源。 |
| `final_svg_voice.mp4` | `final.mp4` 的字节一致副本，仅作备份。 |

## 音频链路

主 SVG 内嵌轨道 → `tools/extract_svg_audio.py` → `svg_audio.wav` → FFmpeg → `final.mp4`。

`audio/mix.wav` 只是编码器预处理素材，不进入最终 MP4 混音命令。
