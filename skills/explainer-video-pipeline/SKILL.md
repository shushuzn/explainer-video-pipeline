---
name: explainer-video-pipeline
display_name: "讲解视频流水线"
description: 用纯代码 SVG + CodeAudio 流水线制作任意主题的中文知识讲解/投稿视频（文字稿 → 女声旁白 → 暖纸面 SVG 动画 → 内嵌音频 → MP4 → PNG 封面）。当用户要求“做一个主题讲解视频/投稿视频”“基于讲解视频流水线新开一支视频”“改 script.json / visuals.py / anim.js / covers.py”“重配旁白、改画风、改标题简介、重跑或校验流水线”时使用；适用于任何学科主题，不限定具体视频。
---

# 讲解视频流水线

这套工程把“任意主题的文字要点”变成完整投稿视频，不调用视频生成模型：`script.json` 驱动全流程，纯代码生成暖纸面 SVG 动画帧，音频按 CodeAudio（`<cosine>` + `<band>`）编码进 SVG 并在浏览器内解码，最终合成 MP4 并导出 PNG 封面。

基座与当前主题工程就在仓库 `shushuzn/explainer-video-pipeline` 的根目录（工作区父目录的 `explainer-video-pipeline/`）：**所有主题都在这个仓库的根目录上迭代，不新建 GitHub 仓库，也不嵌套 `videos/` 等多套工程**；换主题时在根目录改写 `script.json`、`tools/visuals.py`、`src/anim.js`、`tools/covers.py` 等并提交新 commit，旧主题保留在 git 历史中。

## 一、把主题变成脚本

1. 拆要点：把用户给的标题/要点拆成 8–14 个场景。常用叙事骨架（按主题取舍）：
   - `title` 开场：一个悬念问句 + 本期核心结论；
   - `prereq` 前置知识：3 张卡片补齐必要概念（可选，内容需要时必加）；
   - 定义/算子：主角对象与公式；
   - 关键性质/不变量：3–4 条并列卡片；
   - 可视化直觉：条形账本、柱状谱、对比图、流程链等；
   - 量化/上界/分类讨论：公式块 + 分条条件；
   - 对比/统一/反例/推论；
   - `closing` 收束：一句结论 + 3–4 张要点卡。
2. 写 `script.json`：
   ```jsonc
   {
     "activity": { "title": "...", "subtitle": "...", "intro": "完整简介草稿（可保留结尾统计句，meta 会自动清洗）", "tags": ["..."], "format": "纯代码 SVG 动画" },
     "video": {
       "fps": 24, "width": 1920, "height": 1080,
       "voice": "zh-CN-XiaoxiaoNeural", "voice_rate": "-4%", "voice_pitch": "+0Hz", "voice_volume": "+0%",
       "audio": { "target_lufs": -16.0, "peak_dbfs": -1.0, "bgm": true, "bgm_gain": 0.3, "sfx": true, "sfx_gain": 0.5 },
       "tts_timeout": 30,
       "scenes": [ { "id": "title", "label": "开场 / 主题", "voice": "旁白全稿（口语化，60–140 字/场景）",
                     "captions": ["上半句", "下半句"], "caption_mark": "旁白子串",
                     "duration_pad": 1.15, "beats": { "k1": "旁白子串1", "k2": "旁白子串2" },
                     "sfx": [ {"kind": "whoosh", "at": "-0.08", "gain": 0.7}, {"kind": "pop", "at": "k2", "gain": 0.55} ] } ]
     },
     "pronunciations": { "符号": "读法" }
   }
   ```
   - **`scenes` 必须在 `video.scenes` 下**；每个场景 `captions` 两段，第二段用于后半句，`caption_switch` 由词边界自动算。
   - **`beats` 的值、`caption_mark` 必须是 `voice` 的子串**（发音替换后），否则时间线拿不到节拍；`sfx.at` 可用秒偏移或 beats 键名。
   - 旁白公式/符号写成便于 TTS 朗读的中文（如“X 的转置”“V 减一”），英文术语可保留；`pronunciations` 做兜底替换。

## 二、做美术与动画

1. `tools/visuals.py` 的 `build_main()`：按场景逐个写 `g("scene-<id>", …)` 组，元素 id 必须覆盖 `anim.js` 里所有 `byId('…')`。通用视觉语汇：
   - 画布 1920×1080，纸色 `#f4efe3`，墨色 `#1d2635`，主色红 `#d34a32` / 蓝 `#2f5fb3` / 金 `#b98525` / 绿 `#2f8573` / 紫 `#6f5db3`；
   - 元素：白底圆角卡片（`filter="url(#paperShadow)"` + 顶部色条）、公式框（左侧色条 + 居中 `serif` 大公式）、圆角胶囊标签、编号圆点列表、横向堆叠条（总量守恒型图）、竖柱图（谱/分布）、矩阵方格、印章式结论（旋转 `-4°`）、流程小卡 + 箭头；
   - 布局：左右分栏常见 96px 边距，卡片标题 34px、正文 22–26px、正文小字 18–20px；公式字号按框宽估算（CJK 与符号宽度约等于字号），文案过长先缩字号或拆行，**不要压线/出框**；
   - 底部字幕条与顶栏由固定 chrome 提供，场景内容不要伸进 y<100 或 y>880。
2. `build_voice()` 语音时间线函数各工程通用，直接沿用；改的只是 `OUT`、`names` 里的主 SVG 文件名。
3. `src/anim.js`：只写 `sceneTitle(idx, sc, local)` 的 `if (idx === N)` 分支付；用 `bt('key', fallback)` 取节拍延迟，`reveal(byId(id), local, t0, dur)` 分段揭示，`show()` 常显。开头元素在 `local=0` 前常显，后续随旁白关键词分批出现；底栏字幕/标签/进度条由通用 `setTime()` 处理，不要改 id。
4. `tools/covers.py`：为一句话标题、副标题、核心公式、一个主视觉示意和 1–2 个徽章排版；输出 `cover_16x9.png`（1920×1080）与 `cover_4x3.png`（1600×1200），`cover.png` 复制 16:9。**只出 PNG，不出 JPG**；两个比例分别调坐标，避免元素重叠。

## 三、工程脚手架改动清单

在当前主题工程根目录下逐项改（如需保留当前版用于回看，用 git 分支/提交历史，不要复制出第二套工程目录）：
- `tools/pipeline.py`、`tools/checks.py`、`tools/visuals.py`、`tools/covers.py` 里的主 SVG 文件名（如 `src/<topic>.svg`）；
- `tools/checks.py`：`staged` 揭示断言改成 3–4 个“先隐藏后出现”的 `(元素id, 场景id, beat键)`；`qwen_hits` 允许 `[]` 或 `["README.md"]`；
- `README.md`：换成新主题的目录、章节表、场景数；
- 其余工具（`tools/audio.py`、`tools/codeaudio.py`、`src/codeaudio.js`）一般保持不动；根 `.gitignore` 已排除 `build/`、`output/*`、`src/*.svg`；
- 推送时只 commit/push 到原仓库 `explainer-video-pipeline`，不要另建仓库，也不要在仓库里再嵌套一套工程副本。

## 四、流水线与交付

```bash
python3 tools/pipeline.py doctor         # 环境自检
python3 tools/pipeline.py audio          # 并发 TTS（缓存）+ BGM/SFX + BS.1770 -16 LUFS + SRT
python3 tools/pipeline.py tracks         # 24 kHz hop=384 top-288 q255 CodeAudio 轨道
python3 tools/pipeline.py svg            # 生成主 SVG（内嵌音轨）
python3 tools/pipeline.py verify         # static + Chromium DOM + 解码 + SNR≥42 dB 门禁
python3 tools/pipeline.py preview        # 每场景 3 帧 -> build/preview/，拼图抽检版式
python3 tools/pipeline.py covers         # PNG 封面（断言格式与尺寸）
python3 tools/pipeline.py meta           # 终端直接打印标题与简介（不写文档）
```

- `render`（无损 PNG 逐帧）约 6–9 分钟、`mp4`（x264 crf16 medium + AAC 192k）约 2–3 分钟：**用后台/nohup 启动并轮询 `build/render.log` 与 `build/frames` 数量**，不要在前台命令里干等；`status` 逐项确认 ok / STALE，改过脚本或 SVG 后按需重跑相关阶段。
- 交付：视频（`output/final.mp4`）与封面 PNG 用 `<RichMediaCard>` 传绝对路径；字幕等文档才用 `present_files`。标题与简介直接在回复里给出。
- `build/`、`output/*`、`src/*.svg` 已在 `.gitignore`，成品不入库；**只有用户明确说“推送”才 commit/push**。

## 五、硬性规则与质量红线

- 标题/简介：`meta` 直接打印，不写 title/intro 文档；`intro` 可保留完整草稿，流水线自动剥离末尾的“流水线元信息句”（纯代码 SVG 动画、N 个章节/场景、约 X 分钟/分半/秒、fps、分辨率等），正文不受影响；`verify --level static` 会校验清洗规则和内置断言，**不要用针对单个视频的截止标记**。
- 封面/图片类交付物默认 PNG，保留无损，标题简介标注 PNG 尺寸。
- 视频与源 SVG 中**不得出现参考开源项目名（如 qwen）**，仅 README 可提；不要把“视频生成模型”当卖点。
- 配音固定走现有 `edge-tts` 女声 + CodeAudio 内嵌链路；用户没明说时不要引入别的 TTS/音频方案。
- 改标题/简介不必重渲染；改旁白、字幕、节拍或美术必须重跑对应阶段并让 `verify` 通过、`status` 全 ok。

## 六、常见坑

- 文件必须在 `tools/` 与 `src/codeaudio.js` 正确位置，否则 import/脚本加载失败。
- `src/codeaudio.js` 的 `synthesize()` 峰值处理必须用**逐采样软膝限幅**（仅超出 `peakLimit` 的采样处），不能对整条轨道等比例缩放：整轨缩放会让重建电平偏低、单场景 SNR 掉到 20 dB 上下；正确实现全片 SNR ≈ 46 dB。
- 改 `script.json` 后 `status` 可能显示 `timeline.json STALE`（mtime 变化）：若旁白未变、只是标题/简介改了，不必重跑 `audio`；确需按新鲜度对齐时再重跑 `audio` 或调整 mtime，不要留假 STALE。
- `preview` 的关键帧是 `build/preview/scene_*_c.jpg`（每场景末帧，全部揭示后），拼成 2 张 3×2 拼图即可快速查完所有场景版式；发现压字/重叠及时回改 `visuals.py` 与 `anim.js` 的时机。
- 字幕条字号由 `anim.js` 按文本长度自动降档，长公式放画面卡片，不要塞进 `captions`。
