# explainer-video-pipeline

数据驱动的**中文讲解视频生产管线**：一份内容要点（JSON）→ 分页讲解稿 → 中文神经语音旁白 → 1920×1080 成片。

**换选题只改 JSON，不动代码。**

---

## 它解决什么问题

生成式视频模型做不了讲解视频，这是能力边界，不是提示词问题：

1. **旁白不可脚本化** — 模型一次性产出氛围音，不会照着你的稿子念。而讲解视频的核心恰恰是"讲什么、什么时候讲"。
2. **公式与文字不可控** — 生成模型渲染画面里的文字基本是随机字形，而数学讲解片的主要画面就是公式。
3. **结构不可分镜** — 单次生成约 5 秒、单镜；讲解视频要分章节、多段落、数分钟。

本管线绕开这三条：讲解页用 matplotlib 渲染（公式走 LaTeX 数学排版，完全可控）+ `edge-tts` 合成中文神经语音 + `ffmpeg` 拼装成片。

## 特性

- **单文件**：`explain.py`，无包结构，复制即用
- **数据驱动**：页面内容、旁白、封面全部写在 JSON 里
- **8 种页面布局** + **3 种图表**，新增类型在字典里注册一个函数即可
- **跨平台字体**：自动探测系统中文字体（微软雅黑 / 苹方 / 思源黑体 / 文泉驿…）
- **依赖预检 + 规格校验**：缺 ffmpeg 或 edge-tts 直接给出安装命令，不抛原始异常
- **分阶段执行**：`render` / `voice` / `build` 可单独跑，改文案不必重录全片
- **统一输出**：1920×1080 / 30fps / H.264 + AAC，响度按 `I = −16 LUFS` 归一

## 依赖

| 项 | 说明 |
|---|---|
| Python | 3.9+ |
| FFmpeg / ffprobe | 必须在 PATH 里（`ffmpeg -version` 能跑通） |
| Python 包 | `matplotlib`、`numpy`、`edge-tts` |

```bash
pip install -r requirements.txt
```

FFmpeg 安装：

```bash
winget install Gyan.FFmpeg     # Windows
brew install ffmpeg            # macOS
apt install ffmpeg             # Debian / Ubuntu
```

## 快速开始

```bash
# 1. 校验规格（不产出任何文件）
python explain.py examples/feller.json --only check

# 2. 只渲染页面与封面，快速迭代版式
python explain.py examples/feller.json --only render

# 3. 全流程：页面 + 封面 + 旁白 + 成片
python explain.py examples/feller.json
```

输出落在 spec 文件所在目录：

```
<spec_dir>/build/frames/pageN.png    讲解页（1920×1080）
<spec_dir>/build/audio/pageN.mp3     每页旁白
<spec_dir>/build/cover.png           封面（1920×1080）
<spec_dir>/<project>.mp4             成片
```

## 命令行参数

| 参数 | 取值 | 说明 |
|---|---|---|
| `spec` | 路径 | 内容规格 JSON（必填） |
| `--only` | `all` / `render` / `voice` / `build` / `check` | 只跑某一阶段，默认 `all` |

典型用法：改完文案先 `--only render` 看版式，确认后 `--only voice` 重录旁白，最后 `--only build` 用已有素材合成（秒级）。

## 目录结构

```
explainer-video-pipeline/
├── explain.py              通用脚本（唯一的代码文件）
├── SPEC.md                 JSON 规格完整字段参考
├── SKILL.md                WorkBuddy 智能体技能文档（同源）
├── requirements.txt
├── examples/
│   ├── feller.json         Feller 边界条件 · 8 页 · 约 6 分钟
│   └── krylov.json         奇异漂移热方程 · 4 页 · 约 91 秒
└── LICENSE
```

## JSON 规格

完整字段见 **[SPEC.md](SPEC.md)**。最小骨架：

```json
{
  "project": "我的选题",
  "voice": "zh-CN-YunyangNeural",
  "rate": "-4%",
  "source_note": "内容出处说明",
  "cover": { "layout": "title", "titles": ["标题"], "pills": ["标签1"] },
  "pages": [
    { "layout": "title", "titles": ["标题"], "narration": "旁白稿…" },
    { "layout": "columns", "title": "页标题", "index": "02 — 副标题",
      "formula": "$E=mc^2$", "columns": [...], "narration": "旁白稿…" }
  ]
}
```

**旁白要写成口语读法**，别写 LaTeX：`$t^{-\nu}$` 应写成「t 的负 nu 次方」，否则语音引擎会把符号念错。

## 常见问题

**Q：渲染出方框（缺字）？**
Unicode 数学字符（`p₃` `f″` `∫` `∧` `∞`）在 CJK 字体里通常没有字形。全部改用 `$...$` 数学排版：`$p_{3}$`、`$f''$`、`$\int$`。

**Q：文字压到面板边框？**
`fig.text` 用 `va="top"` 时 `y` 是文字块**顶边**，向下延伸约 `size × 1.4 / 1080 × 1.389` 图高。排标题行与下方面板间距时按这个算。

**Q：渲染报 `PermissionError`？**
上一轮渲染的 PNG 可能被预览进程锁住。换输出目录（改 `work_dir`）即可绕过。

**Q：想加新布局 / 新图表？**
在 `LAYOUTS` 或 `CHARTS` 字典里注册一个函数，函数签名照抄现有的即可，无需改动主流程。

**Q：能换音色吗？**
改 spec 的 `voice`。可用音色：`edge-tts --list-voices | grep zh-CN`。

## 已知限制

- 页面是**静态图**，无运镜、无转场动画（首尾有淡入淡出）。
- 每页时长由旁白长度决定（旁白时长 + `pad` 秒留白），不能单独指定。
- 旁白发音准确性（尤其外文人名与希腊字母）无法自动核验，需人工试听。

## 许可

MIT
