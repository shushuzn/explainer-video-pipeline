# explainer-video-pipeline

纯代码 SVG 数学讲解视频：**符号-普通差模（symbolic-ordinary discrepancy module）**。一支约 **3 分 46 秒** 的讲解片，画面采用阿里 **Qwen-SVG** 项目公开的「纯代码多模态表征」思路，制作成**单文件自包含 SVG**（`<path>`、基本图形、`<linearGradient>`、`<text>` 与代码驱动的透明度/时间轴动画），再由 Chromium 逐帧截图、FFmpeg 与旁白/原创配乐合成为 MP4。


> **成片洁净约束**：`Qwen-SVG` 只在项目 README 与 `refs/` 参考说明中出现；最终视频的画面、旁白、字幕、封面、SVG 源码与 MP4 metadata 均不包含该名称。

## 关于 Qwen-SVG 的使用说明（仅 README 记录）

- 参考项目：`https://github.com/QwenLM/Qwen-SVG`（README、技术报告、官方示例 SVG）。
- 截至制作时，Qwen-SVG 官方仓库公开的是技术报告与示例 SVG，**未公开模型权重、推理代码或公共生成 API**；因此本片不是调用 Qwen-SVG 模型直接生成，而是借鉴该项目公开的**纯代码 SVG 表征方式**：
  - 视觉：全部由 `<path>` / 基本图形、`<linearGradient>` 与排版文字构成；
  - 语言：字幕与公式全部为 `<text>`；
  - 运动：SVG 内嵌脚本按时间轴 `window.setTime(t)` 驱动元素出现与字幕切换；
  - 音频：旁白与配乐经混音后编码为 SVG 内嵌的 CodeAudio 轨道（`<audio xmlns="urn:audio-mdct">` + `<cosine>` / `<band>`，浏览器内 JavaScript 解码重建 PCM）。当前网页播放与 MP4 成片都以 SVG 内嵌轨道作为唯一音源。
- 官方示例 SVG 保存在 `refs/`，仅作结构参考，成片未复用其中素材。

## 本轮改进

1. **视频中完全移除 Qwen-SVG 字样**
   - 顶部栏、片尾徽章、旁白、字幕、封面、SVG 源码与 MP4 metadata 全部检查，`grep -in qwen` 结果为 0（README 除外）。
   - 片尾旁白改为：「所以，差模把两个幂是否相等的问题，化成只依赖诱导子图与奇环位置的比较。从模出发，最后落回图上的奇环。」

2. **修复音画不同步（两层对齐）**
   - 旁白时间线使用流式词边界数据，每个词有真实时间偏移；成片音轨现在从 SVG 的 CodeAudio 轨道解码得到。
   - 字幕不再按场景时长对半切分，而是依据 `caption_mark` 在词边界里定位切换点 `caption_switch`，字幕与旁白实际语句对齐。
   - 画面元素不再用硬编码秒数，而是按 `beats` 的子串在词边界中找到出现时间；`src/anim.js` 在每个场景里按 `sc.beats` 依次揭示图形、卡片与公式，做到「念到哪、出现到哪」。

3. **视觉系统重做：暖纸面编辑 / 数学讲义风**
   - 从旧版深海军蓝 + 霓虹渐变卡片，改为暖象牙纸面（`#f3eee2`）+ 墨色（`#1c2430`）+ 砖红 / 钴蓝 / 赭金 / 鼠尾草绿。
   - 大号 Noto Serif CJK 标题、细墨线图形、白纸卡片、细分隔线与充足留白。
   - 底部深墨字幕条（米白字 + 金色 kicker），13 个场景统一版式。
   - 图中节点、边、公式与拓扑结构重新绘制，保留数学准确性。

4. **旁白切换为女声**
   - 旁白换为 `zh-CN-XiaoxiaoNeural` 女声，重新生成词边界时间线、字幕与全部帧，画面节拍继续跟随旁白的词边界。

5. **工程与版式第二轮打磨**
   - 场景标题不再在动画脚本里硬编码，直接读取 `timeline.json` 的 `label`；字幕编号按场景总数自动生成。
   - 长字幕按字数自动降级字号，避免英文公式与中文说明挤在底部字幕条内。
   - 被删分量、渐近多项式、伴随素持久性徽章等节奏点改为跟随旁白 beat 分段揭示；渲染器遇到页面脚本错误会直接失败，不再静默出片。
   - 数学下标标签改为 SVG 子标排版；局部贡献卡片去掉符号化标记，文字改为“最大独立集”。
   - 静态校验覆盖 SVG ID、时间线场景标签、字幕一致性与 README 外的禁用字样；DOM 校验覆盖激活场景、字幕文案、场景编号与分段揭示透明度。

6. **接入 Qwen-SVG 的 CodeAudio：SVG 自己带语音**
   - `tools/codeaudio.py`：把已有旁白素材按 13 个场景切成 13 条 CodeAudio 轨道，用 MDCT 编码为 `<audio xmlns="urn:audio-mdct">` 下的 `<cosine>` 系数与 `<band>` 噪声带；默认 16 kHz、hop 128、每帧保留全局 top-128 系数，并在每个语音相关频段保留 8 个强系数。13 条轨道共约 7.29 MB，Python 侧重建 SNR 约 21.48–21.84 dB。
   - `src/codeaudio.js`：浏览器端解码器，校验轨道参数后缓存窗函数与余弦基底，逐帧合成 PCM，并导出 `window.CodeAudio`。
   - `src/math_discrepancy.svg` 与 `src/voice_test.svg` 均内嵌 13 条 CodeAudio 轨道与解码器；主 SVG 不再依赖外部媒体，单文件即可携带完整语音数据。
   - 最终成片音轨链路固定为：主 SVG 内嵌轨道 → `tools/extract_svg_audio.py` 解码为 `output/svg_audio.wav` → FFmpeg 封装进 `output/final.mp4`。`audio/mix.wav` 只作为编码器预处理素材，不进入最终 MP4 混音命令。
   - `src/voice_test.svg` 的播放按钮改用 Web Audio API 播放内嵌 CodeAudio 解码结果，浏览器直接打开即可播放，不再引用 `../audio/mix.wav`；点击播放后先显示「正在解码 CodeAudio」进度，解码约 1.7 秒，随后按旁白时间线推进字幕、节拍与进度条。同时修复了按钮文字遮挡点击的问题。
   - `tools/check_project.py` 新增断言：两份 SVG 各含 13 条内嵌轨道、总采样数 3,612,544、无外部 `src`，并在 Chromium 中实际解码、播放、暂停、回到开头，核对时长与时间推进。

## 成片

| 项目 | 内容 |
| --- | --- |
| 成片 | `output/final.mp4` |
| 时长 / 画幅 | 约 225.78 秒 / 1920×1080 / 16:9 |
| 帧率 / 编码 | 24 fps / H.264 + AAC 48kHz 立体声（音轨由主 SVG 的 CodeAudio 解码） |
| 帧数 | 5419 帧 |
| 封面 | `output/cover.png`（1920×1080，暖纸面版；另附 16:9 / 4:3 PNG） |
| 字幕 | `output/subtitles.srt`（已烧录到画面底部） |
| 单文件 SVG | `src/math_discrepancy.svg` |

## 内容结构（13 个场景）

1. **开场**：符号幂比普通幂大多少？
2. **01 边理想**：图 G、边理想 `I(G) = (x_i x_j : {i,j} ∈ E(G))`、普通幂与符号幂
3. **02 定义 Dₜ**：`Dₜ = I(G)⁽ᵗ⁾ / I(G)ᵗ`，一致时整块为零
4. **03 短正合列**：`0 → Dₜ → R/Iᵗ → R/I⁽ᵗ⁾ → 0`，正则度三段不等式接力
5. **04 奇环上界**：合格奇环 C、闭邻域 `N[C]`、剩余图直和，上界形如 `2(t−p)+1 + reg(剩余图普通幂)`
6. **05 证明工具箱**：加权 Hall 匹配、加权顶点覆盖、冒号与求和、最大超额独立集交换、Gallai–Edmonds 分解
7. **06 三个差模**：`Iᵗ ⊆ 整闭包(Iᵗ) ⊆ I⁽ᵗ⁾`，符号/普通、符号/整闭包、整闭包/普通
8. **07 精确见证**：长度 `2q−1` 的诱导奇环；整闭包/普通对应总长 `2q` 的一对分离诱导奇环
9. **08 首次非零层**：完全分解、Betti 多项式、Cohen–Macaulay 判据
10. **09 统一 CM 准则**：删去二部图分量后每个诱导奇环支配剩余图，被删分量仅孤立点/单边；充要条件与深度公式
11. **10 局部挠长度**：坐标素理想、残余图挠性、第一层数最大独立集、三个模局部长度主项比较、卷积与渐近多项式
12. **11 边乘法**：沿一条边同时相乘，逐层嵌入多份拷贝，伴随素集合持久性
13. **收束**：从模出发，落回图上的奇环

## 目录角色

| 类别 | 路径 | 作用 |
| --- | --- | --- |
| 源码与配置 | `script.json`、`src/`、`tools/`、`audio/codeaudio/`、`refs/` | 管线脚本、动画源码、内嵌 CodeAudio 轨道元数据与参考样本。 |
| 发布产物 | `output/` 内的 `final.mp4`、PNG 封面、`subtitles.srt`、`title_intro.md` | 可直接投稿或演示的成品。 |
| 中间产物 | `frames/`、`preview/`、`audio/scene_*`、`audio/mix.wav`、`output/svg_audio.wav` | 渲染缓存、预处理音频和临时解码音轨，不提交仓库。 |

## 工作流

```text
explainer-video-pipeline/
├── .gitignore                  # 排除帧、预览、缓存和中间音频
├── script.json                 # 13 个场景的旁白、字幕、beats、caption_mark
├── src/
│   ├── anim.js                 # 按 timeline 的 caption_switch / beats 驱动动画
│   ├── codeaudio.js            # CodeAudio 浏览器解码器（window.CodeAudio）
│   ├── math_discrepancy.svg    # 最终单文件动画（内嵌 13 条 CodeAudio，不含禁用字样）
│   ├── voice_test.svg          # 浏览器打开的内嵌语音测试页（无需外部音频）
│   ├── cover_16x9.svg          # 16:9 封面 SVG
│   └── cover_4x3.svg          # 4:3 封面 SVG
├── tools/
│   ├── generate_audio.py       # 旁白词边界 + numpy 配乐 + timeline + SRT（仅重做旁白素材时用）
│   ├── codeaudio.py            # 把已有旁白素材编码为内嵌 CodeAudio 轨道（audio/codeaudio/）
│   ├── extract_svg_audio.py     # 从主 SVG 解码 CodeAudio 轨道为 output/svg_audio.wav
│   ├── build_svg.py            # 生成暖纸面单文件 SVG（自动嵌入 CodeAudio）
│   ├── build_voice_test.py     # 生成内嵌 CodeAudio 的语音测试页
│   ├── check_project.py        # SVG ID、时间线、字幕、禁用字样与 DOM 分段揭示校验
│   ├── render_frames.py        # Playwright/Chromium 逐帧截图（支持 --preview / 分片）
│   └── render_covers.py        # 导出 16:9 与 4:3 封面
├── audio/
│   ├── timeline.json           # 场景起止、词边界与字幕切换点
│   └── codeaudio/              # index.json + track_00.xml … track_12.xml（提交）
├── refs/                       # 参考 SVG（仅结构参考，不参与成片）
└── output/
    ├── README.md               # 发布产物与中间产物说明
    ├── final.mp4               # 最终成片
    ├── cover.png / cover_16x9.png / cover_4x3.png
    ├── subtitles.srt
    └── title_intro.md
```

## 重新生成

环境：Python 3.12、`numpy`、`playwright`、`Pillow`、`ffmpeg`、Chromium（`/usr/local/bin/chromium`）、Noto Sans/Serif CJK 中文字体。安装 Python 依赖：`pip install -r requirements.txt`。只有需要重做旁白素材时才运行 `generate_audio.py`（它依赖 `edge-tts`）；成片重建只需要已有轨道。

```bash
cd /home/user/Doubao/chats/38460991647723266/explainer-video-pipeline

# 1. 音频、词边界时间线、字幕（已缓存场景音频时会复用）
python3 tools/generate_audio.py

# 2. 编码内嵌 CodeAudio 轨道，再生成单文件 SVG 与语音测试页
python3 tools/codeaudio.py --force
python3 tools/build_svg.py
python3 tools/build_voice_test.py

# 2b. 从主 SVG 内嵌 CodeAudio 轨道解码成片音轨
python3 tools/extract_svg_audio.py

# 3. 静态 + DOM 校验（ID、时间线、字幕、禁用字样、分段揭示、语音测试页）
python3 tools/check_project.py

# 4. 预览（每场一帧）
python3 tools/render_frames.py --preview

# 5. 逐帧渲染（每段 400 帧约 34–37 秒，避免单次过长）
python3 tools/render_frames.py --start 0 --end 400
# ... 依次渲染至 --start 5400 --end 5419

# 6. 合成 MP4
ffmpeg -y -framerate 24 -i frames/frame_%05d.jpg -i output/svg_audio.wav \
  -c:v libx264 -preset veryfast -crf 19 -pix_fmt yuv420p \
  -c:a aac -b:a 192k -ar 48000 -ac 2 -shortest -movflags +faststart \
  -metadata title="符号-普通差模：图边理想的一次图论解剖" \
  -metadata comment="纯代码 SVG 动画 · SVG 内嵌语音轨解码 · 原创合成配乐 · FFmpeg 编码" \
  output/final.mp4

# 7. 封面（16:9 与 4:3）
python3 tools/render_covers.py
```

## 参考

- Qwen-SVG 项目：https://github.com/QwenLM/Qwen-SVG
- Qwen-SVG 博客：https://qwen.ai/blog?id=qwen-svg
- 技术报告：https://arxiv.org/abs/2612.15631
