# longform-kit · 长文转视频工具包

给 Grok Bot 使用，也可以整包交给 WorkBuddy、Muse 等合作助手。目标：内容优先、画风稳定、出片更快——把能机械执行的规则收成工具和验收清单，技能只留目标和确认点。支持中文 / 英文输出，以及全文版 / 2–3 分钟精华版。

## 目录

```text
longform-kit/
  README.md
  SKILL.md              # 瘦技能（草稿；不自动替换线上技能）
  ACCEPTANCE.md         # 验收清单（合格结果）
  LICENSE               # MIT
  OPEN-SOURCE.md        # 上游 explainer-video 来源与许可
  tools/
    tts/cli.py          # 配音
    render/cli.py       # 渲染
    palette/cli.py      # 查色板
    components/cli.py   # 拉元件
    qa/align_check.py   # 抽帧量窗口内容区里元素组的四边边距（对齐居中检查）
    qa/shot_check.py    # 空镜头 / 文字重叠 / 文字超出卡片 / 相邻句画面几乎不变的「待复核」提示
    render/box_recorder.js  # 检查用：记录画布绘制包围盒，不改变画面
    schemas/            # 输入输出 JSON Schema
  assets/
    manifest.json
    palettes/
    characters/
    components/
  licenses/
  examples/
```

## 硬约定

1. **一篇定一种画风**。分镜共用该画风的色板、角色和元件，不按分镜另挑模板。
2. **模板只定画风**，不照搬样片剧情。
3. **密钥不进包**：TTS 密钥从本机配置文件读取：输入 `key_file` → 环境变量 `LONGFORM_TTS_KEY_FILE` → 默认 `~/.config/longform-kit/dashscope_api_key`。
4. **线上技能不自动替换**：本包内 `SKILL.md` 是草稿；要替换现有技能须用户明确同意。

## 工具怎么调用

均从 stdin 或 `--input file.json` 读 JSON，向 stdout 写 JSON。失败时 `ok: false` 并带 `failures`。

### 1. 配音

```bash
python3 tools/tts/cli.py --input /path/to/tts.input.json
```

最小输入（中文，默认）：

```json
{
  "lines": ["这份整理来自土豆姐。", "土豆姐就是 Lauren Tan。"],
  "title": "示例标题",
  "out_dir": "/tmp/tts-out",
  "voice": "Cherry",
  "output_lang": "zh",
  "speed": 1.1,
  "target_lufs": -16,
  "gap_seconds": 0.24
}
```

英文配音（`output_lang` 与 `language_type` 二选一即可）：

```json
{
  "lines": [
    "Same sushi spot, same camera.",
    "One storytelling change took it from a few hundred views to 1.8 million."
  ],
  "title": "The Psychology Behind Addictive Storytelling",
  "out_dir": "/tmp/tts-out-en",
  "voice": "Ethan",
  "output_lang": "en",
  "speed": 1.08,
  "target_lufs": -16,
  "gap_seconds": 0.24
}
```

- `output_lang`: `zh`（默认）→ DashScope `language_type=Chinese`；`en` → `English`。也可直接传 `language_type`: `Chinese` | `English` | `Auto`。
- 音色：默认 `Cherry`（中英皆可）。英文常用 `Ethan`（男声）、`Chelsie` / `Serena`（女声）。引擎为 DashScope `qwen3-tts-flash`，密钥仍从本机配置读取。
- 也可给 `script_path`（Markdown，跳过首行标题与空行后的句子）。输出含 `narration_path`、`timeline_path`、`pauses`、`loudness`、`language_type`、`ok`。

### 2. 查色板

```bash
python3 tools/palette/cli.py --input '{"style_id":"desktop-stickman-studio"}'
```

### 3. 拉元件

```bash
python3 tools/components/cli.py --input '{"style_id":"desktop-stickman-studio","ids":["window-shell","stickman","cursor-arrow"]}'
```

不传 `ids` 则返回该画风下全部已登记元件。

### 4. 渲染

```bash
python3 tools/render/cli.py --input /path/to/render.input.json
```

最小输入：

```json
{
  "scene_dir": "/path/to/chapter",
  "timeline_path": "/path/to/timeline.json",
  "audio_path": "/path/to/final_mix.wav",
  "width": 1920,
  "height": 1080,
  "fps": 30,
  "chapter_kind": "opening",
  "title": "章节标题",
  "tail_hold_seconds": 1.5,
  "out_path": "/path/to/out.mp4",
  "review_dir": "/path/to/review"
}
```

`scene_dir` 内需有 `base_lib.js` 与 `scenes.js`（`scenes.js` 可用 `__TIMELINE__` 占位）。渲染用本机 Chrome + puppeteer-core。 puppeteer-core 的查找顺序：输入 `puppeteer_path` → 环境变量 `LONGFORM_PUPPETEER_PATH` → 本仓库 `node_modules/puppeteer-core`（在仓库目录执行 `npm install puppeteer-core`）→ Node 默认模块解析。

chapter_kind 可取 opening（开头章）、body（正文章节）、closing（独立结尾章）。

#### 个人品牌（可选，brand.json）

品牌信息放在配置文件里，不写进工具包：

- 读取顺序：输入里的 brand（对象，或 false 表示本次关闭）→ brand_path → 环境变量 LONGFORM_BRAND_PATH → 本机默认 ~/.config/longform-kit/brand.json。自动读取默认文件时，只有 "enabled": true 才生效；配置里 "enabled": false 表示关闭。都不存在或未启用时，渲染结果与原来完全一致。
- 字段：name、handle、tagline、cta、avatar_path、intro_badge（enabled、position）、outro_card（enabled、duration_seconds，默认 4 秒）。见 tools/schemas/brand.schema.json，中性示例见 examples/brand.sample.json。
- 头像会转成内嵌图片写进渲染页面，headless Chrome 不依赖文件路径加载；头像文件不存在时改用品牌名首字的圆形徽章，不报错。
- 开头章（opening）且 intro_badge.enabled 时，在角落画半透明小胶囊角标（圆形小头像 + 品牌名 + 账号）。默认右上角；标题太长会和角标相撞时，横屏改放到顶部边缘、标题上方，竖屏改放到标题下方、仍在标题带内的角落。不做片头卡。
- 结尾章（closing）且 outro_card.enabled 时，在旁白和片尾定格之后追加品牌落版卡（默认 4 秒，平滑淡入，用画风色板的背景色和强调色），期间音频补静音，成片时长相应增加。输入里 outro_card 为 true 可让其他章节也追加，为 false 可让结尾章不追加。
- mode 为 keyframes 的快检同样支持这些参数；启用落版卡时会多抽一帧落版卡中点（标签 brand_outro）。
- 交给 WorkBuddy 或他人使用时，只需把自己的 brand.json 放到 ~/.config/longform-kit/brand.json，或渲染时传 brand_path。

## 输出语言与成片规格

| 参数 | 取值 | 默认 | 说明 |
|------|------|------|------|
| `output_lang` | `zh` \| `en` | `zh` | 口播、字幕、画面文字的语言。英文配音见上方 TTS 示例 |
| `format` | `full` \| `highlight` | `full` | `full`=按章连播的全文版；`highlight`=2–3 分钟精华版（适合 X 信息流） |

### 英文模式要点

- 原文英文 + `output_lang=en`：口播直接写英文口语，不要先译中文再回译。
- 原文中文 + `output_lang=en`：写成自然英文口播，不逐句硬译；论点与例子保留。
- 字幕：`tools/qa/subtitle_overflow_check.py` 与运行时 `wrapSubMeasured` 均按**单词边界**断行，禁止在单词中间切开；英文标题过长时自动降字号。
- 品牌：`brand.json` 已是英文时可直接用于英文片的角标与落版卡。

### 精华版（format=highlight）要点

- 总时长 **120–180 秒**（含品牌落版卡）。
- 从长文提炼核心结论、主要论点和关键例子，不写成提纲念稿。
- 建议章节：开头 40–60 秒 → 1–2 个正文短章共 50–90 秒 → 结尾 15–25 秒（收回悬念 + 6–10 秒带走卡 + 3–5 秒品牌卡）。
- 开头写法与全文版相同（先钩子与看点，人物出处放后）；验收见 `ACCEPTANCE.md` F 节。

## 推荐制作顺序

1. 先单独让用户确认画幅，再分别确认**输出语言**和**成片规格（全文版/精华版）**，然后推荐并确认画风（一篇一种语言、一种规格、一种画风）。
2. 根据文章内容猜出几个可能的观众选项（允许手输）让用户确认，再按回答与已选语言/规格写全篇剧本和口语短句口播稿（各章标题和口播稿一次写完），让用户一起确认。因为开头与后续章节要去重、章间要用但是 / 所以（英文用 but / so）衔接，所以全篇一起定稿，之后再拆给各章分头制作。开头先点出全文最值得看的结论和看点，前 2 秒用具体反差开悬念并给一句权威背书，核心答案留到后面揭晓，人物和出处放在这之后；观点落到这类观众自己的处境，句子用转折/因果推进。开头后面的章节要和开头去重，开头已经讲过的身份、出处、结论和要点不再整段重讲。全文版整片最后另设独立结尾章（约 20–35 秒）：先用 2–3 句话收回开头悬念并给出可转述的一句话结论，再留 10–15 秒总结卡定格，启用品牌时最后接 3–5 秒品牌落版卡。精华版结尾可缩短到约 15–25 秒（带走卡约 6–10 秒），整片控制在 3 分钟以内。写法和结尾章的合格标准见 `ACCEPTANCE.md`。
3. 开头章先单独做：`palette` / `components` 取色板与元件，写开头章 `scenes.js`；`tts` 配音并得到时间轴（`ok` 为 false 则先改稿或重录）；`render` 一次渲成带标题、字幕、片尾的成片；按 `ACCEPTANCE.md` 核对，含窗口内容居中（`qa/align_check.py`）。开头章放到用户指定的位置（或本地交付），给用户确认，作为画风样板（字号、卡片风格、角色比例、字幕位置）。用户确认前不开始后续章节。
4. 后续各章参照开头章的写法和公共元件，按第 3 步同样的配音、分镜、渲染、核对流程并行制作，可交给多个 agent 分头做：配音、写分镜代码、关键帧快检、镜头检查可以 3–4 章同时进行；30fps 正式渲染最多 2 章同时进行，其余排队，避免抢 CPU、内存和 `/dev/shm` 临时空间。
5. 各章做完后，统一拼成整片，把各章和整片放到用户指定的位置（或本地交付），一起给用户审。

分镜写好后、正式渲染前，建议先跑关键帧快检（第 6 节）和镜头检查（第 7 节），确认待复核项后再做 30fps 正式渲染。

## 交给 WorkBuddy / Muse

整包复制或打包 `longform-kit/`。对方把 `SKILL.md` 放进自己的技能目录，按同样方式调用四个 CLI。资产与 schema 一并带走。

## 绘制元件（desktop-stickman-studio）

运行时目录：`assets/runtimes/desktop-stickman-studio/`

`render/cli.py` 在给定 `style_id` 时会自动注入色板与该运行时，分镜目录只需 `scenes.js`，不必再复制 `base_lib.js`。

```bash
python3 tools/components/cli.py --input '{"style_id":"desktop-stickman-studio","ids":["sticky-note","stickman"]}'
```

渲染默认并行 JPEG 帧（`/dev/shm`）再交给 ffmpeg；配音默认 5 路并发。

交给 WorkBuddy / Muse 时整包复制即可。explainer-video 色板在 `assets/`；完整模板库可另附并保留 MIT 声明。当前流程不使用 OpenMontage。

### 5. 对齐居中检查

```bash
python3 tools/qa/align_check.py <成片.mp4> <标记> <check.json>
```

`check.json` 写各场景窗口外框 `windows: {"A": [x, y, w, h]}` 和抽检点 `samples: [{"label": "s1", "t": 0.974, "window": "A"}]`（t 取每句中点）。输出每个抽检点的左、右、上、下边距，左右差或上下差超过约 12 px 标 NG，并生成画出内容区与元素外接框的标注图和总览图。

### 6. 关键帧快检（正式渲染前）

`bash
python3 tools/render/cli.py --input '{"mode":"keyframes","scene_dir":"/path/to/chapter/src","timeline_path":"/path/to/timeline.json","style_id":"vox-halftone","title":"章节标题","out_dir":"/path/to/keyframes","record_boxes":true}'
`

- 按时间轴每句口播的中点各渲一帧（正文章节另加章节转场卡中点；结尾章启用品牌落版卡时另加落版卡中点），输出 `frames/*.jpg` 和带句号、时间戳、口播句的联系表 `contact_sheet.jpg`，不编码视频、不需要音频。
- `keyframe_points: "midpoints+start"` 可另取每句开始后 0.12 秒；`times: [...]` 可指定时间点。
- `record_boxes: true` 时同时写出每帧的画布绘制包围盒 `frames/*.boxes.json`，供镜头检查判断重叠和越界。
- 不写 `mode` 或 `mode: "full"` 时仍是原来的 30fps 正式渲染，行为不变。
- 用途：改完分镜先看联系表，确认画面后再正式渲染，避免每改一处都全量重渲。

### 7. 镜头检查（只提示，不判失败）

`bash
# 从分镜源码：渲关键帧 + 记录包围盒，检查空镜头、文字重叠、文字超出卡片
python3 tools/qa/shot_check.py --scene-dir /path/to/chapter/src --timeline /path/to/timeline.json --style-id vox-halftone --out-dir /path/to/shot_check
# 用已有的关键帧快检输出
python3 tools/qa/shot_check.py --keyframes /path/to/keyframes --out-dir /path/to/shot_check
# 从成片抽每句中点：能做空镜头和相邻句相似度检查（成片里没有绘制包围盒，重叠/越界不做）
python3 tools/qa/shot_check.py --video /path/to/chapter.mp4 --timeline /path/to/timeline.json --out-dir /path/to/shot_check
`

- 空 / 过空：统计标题带下沿到字幕带上沿之间主体区域的边缘密度 `content_ratio`。低于 `blank_below`（默认 0.0115）提示「接近空白」，低于 `sparse_below`（默认 0.0146）提示「内容很少」。阈值写在报告 `thresholds` 里，可用 `--blank-below` / `--sparse-below` 或 `--config` 调整；`--safe-top` / `--safe-bottom` 可改主体区域边界（默认按 1080 高的 212 和 852）。
- 重叠 / 越界：根据画布实际绘制调用记录的包围盒（已处理位移、缩放、透明度、裁剪，并忽略后来被不透明填充完全盖住的元素），提示「文字互相重叠」和「文字超出所属卡片」。「文字压图形」没有做：曲线、箭头、人物等图形的包围盒含大量空白，按包围盒判断容易误报，仍需看图。
- 相邻句画面几乎不变：比较相邻两句的中点关键帧，只看标题带与字幕带之间的主体区域。先缩到 480 宽，分成 8×16 个格子，格子内灰度平均绝对差 > 4 算这个格子变了；变了的格子 ≤ 3（128 格的约 2%）就提示「相邻句画面几乎不变」，连续几对都几乎不变时合成一段，并给出这一段从首句开始到末句结束的秒数。章节转场卡和每句开始帧不参与比较。
  阈值依据：在已交付的爆款故事心理学视频 6 章共 151 对相邻句上，主体完全不变的相邻句变了 0–1 格；只新增一个小标签、标注或高亮推进一格的相邻句至少变了 4 格；中间的 2–3 格是几乎看不出差别的细小变化。取 ≤ 3，既标出静态停留，也不把小幅高亮推进算进去。可用 `--similar-max-blocks` 调整，`--no-similar` 关闭。每段另存一张并排图到 `similar/`。
- 所有结果都是「待复核」：刻意留白或设计如此的镜头看图确认后可以放行。报告 `shot_check.json` 列出 warnings，另有标注图 `annotated/` 和汇总图 `warnings_sheet.jpg`。有提示时仍以 0 退出；只有输入文件缺失或损坏时才非零退出。
- 检查只负责挑出可疑镜头，不规定中间主画面怎么画。
