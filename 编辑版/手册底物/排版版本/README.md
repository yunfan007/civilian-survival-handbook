# 平民求生手册 — LaTeX 排版工程

> 工程构造的逐层说明见《[解读.md](解读.md)》。
> 单文件版（自足、可独立编译）位于 `单文件版/`，由 `python tools/build_single.py` 从本工程生成。

## 工程结构

```
排版/
├── main.tex                  主文件(文档类、全局装配)
├── build.py                  构建脚本(自动跑到目录/书签收敛)
├── body.tex                  正文装配清单(由脚本生成)
├── styles/
│   ├── colors.tex            全书色板(藏青/暗金/砖红)
│   ├── layout.tex            版面、字体、五级编号、目录、页眉页脚
│   ├── icons.tex             会标(位图)与 TikZ 册图标、警示、技能卡
│   └── boxes.tex             册分部页、册导语、警示框、技能卡框
├── frontmatter/
│   ├── cover.tex             封面
│   ├── titlepage.tex         扉页(主书名页正面)
│   ├── copyright.tex         版权页(主书名页背面, 按 GB/T 12450)
│   └── colophon.tex          出版说明与安全声明
├── assets/
│   ├── logo.png              会标原色透明版(浅底)
│   ├── logo-outline.png      会标白描边版(深底)
│   └── logo-mono.png         会标灰单色版(页眉)
├── chapters/
│   ├── bookintro-N.tex       各册导语(由脚本生成)
│   └── part-NN.tex           30 个部(由脚本生成, 每部一个文件)
└── tools/
    ├── build_book.py         Markdown → LaTeX 转换脚本
    ├── check_sync.py         tex 与 Markdown 内容一致性审计
    ├── build_single.py       多文件工程 → 单文件版
    └── make_logo.py          会标去白底, 生成三个版本
```

## 层级与编号体系

源文档层级到 LaTeX 的映射（编号全部由 LaTeX 自动生成，与源文档条款号一致）：

| 源文档 | LaTeX 命令        | 编号样式                       | 数量 |
|--------|-------------------|--------------------------------|------|
| 册     | `\bookpartpage`   | 第一册 … 第七册                | 7    |
| 部     | `\chapter`        | 第一部 … 第三十部 · CODE       | 30   |
| 卷     | `\section`        | 第一卷 …                      | 77   |
| 章     | `\subsection`     | 第一章 …（部内连续编号）       | 320  |
| 节     | `\subsubsection`  | 第一节 …                      | 125  |
| 框     | 警示框 / 技能卡框 | 章内连续序号（如「第一章-1」） | 348  |

“框”是手册的最小知识单元，不是标题层级：警示框与技能卡框共用 `boxno`
计数器，计数器挂在 `subsection` 上，每进一章自动归零，因此框号形如
`第一章-1`（第一章内第 1 个框），全书唯一、可交叉引用。

### 编号体系（4.4.0 起）

- **全中文五级编号**：册 / 部 / 卷 / 章 / 节 一律中文数字（第一册…第七册、
  第一部…第三十部、第一卷…、第一章…、第一节…），由 `layout.tex` 的
  `\thepart` / `\CTEXthechapter` / `\thesection` / `\thesubsection` /
  `\thesubsubsection` 自动复现，与源文档条款号一致。
- **章在「部」内连续编号**：`ctexbook` 默认 `subsection` 随 `section`（卷）复位，
  印出来会变成「每卷第一章」，与源文档的章号及全书两千余处交叉引用全部对不上。
  `main.tex` 用 `\counterwithout{subsection}{section}` 解除复位，再用
  `\AddToHook{cmd/chapter/before}{\setcounter{subsection}{0}}` 在每部开头清零；
  `\counterwithout` 会把 `\thesubsection` 重定义为纯数字，故随后补回
  `第\chinese{subsection}章`。改动后章号严格等于源文档按部编定的章号。
- **美军标准出版物代号**：参照 FM / ATP / TC / TM / AR / STP / DA PAM 等
  美军标准条例参考出版物编号法，每个「部」按主题挂载一个代号（如
  `· ATP 5-0`），挂在部标题与章标题上，作为引用标签。三十部 → 代号映射
  见《`../../CHANGELOG.md`》4.4.0 节的映射表（19 个沿用 4.3.0 定稿，
  11 个按主题补配）。

### 册序

| 册 | 名称 | 部号 | 说明 |
|----|------|------|------|
| 第一册 | 方法论册 | 1 | 通用方法论，前置 |
| 第二册 | 日常册 | 2–4 | 日常与轻度灾害 |
| 第三册 | 重灾册 | 5–8 | 区域性崩溃 |
| 第四册 | 动乱册 | 9–13 | 社会秩序瓦解 |
| 第五册 | 崩溃册 | 14–22 | 文明崩溃 |
| 第六册 | 重建册 | 23–27 | 崩溃之后的时间线延续 |
| 第七册 | 心理和伦理册 | 28–30 | 心理脱敏 / 速查 / 附则，工具层殿后 |

册序调整用 `python tools/reorder_volumes.py`（含 dry-run），它会同时重排
部号并把全书交叉引用一起改写——只挪册不动号，会出现部22→部26→部23 的跳跃。

- **目录**收录到“节”，五级齐全，559 条（7 册 + 30 部 + 77 卷 + 320 章 + 125 节，末卷为技能卡总索引）。
- **PDF 书签**收录到“框”，六级嵌套，907 条（7 册 + 30 部 + 77 卷 + 320 章 + 125 节 + 348 框）。
  框不进印刷目录，避免 348 条框条目把目录撑到十页以上；需要按框定位时用书签。
- 书签层级：册 -1、部 0、卷 1、章 2、节 3、框 4。册必须比部低一级，
  否则 PDF 阅读器里“第一册”和“第一部”会并排成同级。

## 会标

`Dfrisc俱乐部会标.jpg`（白底，在 `../正文/素材/`）经 `tools/make_logo.py` 处理成三个透明 PNG：

- `logo.png`：原色，用于白纸（扉页、版权页）。
- `logo-outline.png`：白描边，用于深藏青底（封面、册分部页）。船体是深藏青，
  不描边会与底色糊成一片。
- `logo-mono.png`：灰单色，用于页眉 1.35em 小尺寸，与灰字行同调。

素材改动后重跑 `python tools/make_logo.py` 即可，无需手动抠图。

## 书名页与版权页（内部出版物体例）

本手册为俱乐部内部出版物（《Dfrisc俱乐部基本纲要》第一千零八条），不适用 GB/T 12450
的 CIP／ISBN 体例，前置页按第五十二章（内部出版物）编排：

- **主书名页正面**（`titlepage.tex`，扉页）：书名、著作责任者、编印者。
- **主书名页背面**（`copyright.tex`，版本记录页）：
  - 版本记录：书名、编著、主编机关、发布机关、责任编辑、编印核准、出版审查、
    书籍号、版本号、发布日期、开本、印张、字数、印数；
  - 第一千零十一条要求载明名称、版本号、发布日期与发布机关，故表首列书名、
    发布日期记至日（2026 年 11 月 27 日）；
  - 第一千零十三条（修正与再发行）：表下附修订要点、生效日期与
    “旧版停止流通”表述，作为修正版的著录要件；
  - 编印核准与出版审查分别对应第一千零九条（工委核准、三日内报秘书处备案、
    七日异议期）与第一千零一十条（秘书处初审）；
  - 书籍号 931-26-001，按第一千零一十一条所定九位编码排定：语言类别 9（简体中文
    白话文，附表一）、内容类别 31（技术文献，附表二技术类）、年份 26、流水号 001；
    本手册属技术参考书，故取技术类而非文艺单篇（原 917-26-002 的 17 为“中长之单篇”，
    42/61 为“专题文集”体裁码，均不适用于本书），最终以中央秘书处编定书为准；
  - 开放公布声明按《Dfrisc俱乐部开放内容协议》（POCA v1.0）表述：允许复制、
    修改、演绎与商业使用，不以署名为条件；署名权不因开放公布而转移。
- 出版说明与安全声明独立成页（`colophon.tex`）。

可核算项按实际数据填写：汉字 689,812 个（版面计 689 千字，截尾取整）、
印张 67.94（1087 页，A4 16 开，16 页为一印张）、印数 1～3000 册。

## 环境准备

1. 安装 MiKTeX(含 XeLaTeX):

   ```
   winget install --id MiKTeX.MiKTeX -e
   ```

2. 开启宏包自动安装(首次编译时自动下载缺失宏包):

   ```
   initexmf --set-config-value "[MPM]AutoInstall=1"
   ```

3. 字体使用 Windows 系统自带字体，无需额外安装:
   正文宋体(SimSun)、标题黑体(SimHei)、引文楷体(KaiTi)、封面微软雅黑(Microsoft YaHei)、
   希腊字母 Times New Roman。

## 编译方式

**从源 Markdown 全量重建**（推荐）：

```
python tools/build_book.py          # Markdown -> chapters/*.tex + body.tex，并自校验
python tools/check_sync.py          # 审计 tex 与 Markdown 内容是否一致
xelatex main.tex                    # 第一轮
xelatex main.tex                    # 第二轮（目录/页码/书签收敛）
xelatex main.tex                    # 第三轮（确保交叉引用全部稳定）
```

`build_book.py` 每次会清空并重写 `chapters/`，**不要手工改 `chapters/*.tex`**——
改动会在下次重建时被覆盖，要改请改源 Markdown 或 `tools/build_book.py`。

`check_sync.py` 做三件事：逐条比对 568 个标题是否落盘、抽查 13000+ 处正文片段是否
出现在 tex 中、逐部比对汉字数（容差 1%）。全部通过时输出「一致性审计通过」。

**只重排不改内容**时，直接跑 `xelatex main.tex` 三轮即可，不必重建章节。

**单文件版**（自足、可独立编译，用于投稿或分发）：

```
python tools/build_single.py        # 输出 单文件版/平民求生手册_单文件版.tex
```

### 从 Markdown 到 LaTeX 的几处约定

转换不是逐字照搬，下列变换是**有意的**，不影响内容，但会让 tex 与 md 的字面形式不同：

| 源 Markdown | tex | 原因 |
|---|---|---|
| `第一章　xxx`、`第一节　xxx` | `\subsection{xxx}` 等 | 编号交给 LaTeX 自动生成，避免与手写编号冲突 |
| `第四章之一　xxx` | `\subsection*{…}` + `\addcontentsline` | 附章不占编号，否则其后章号全部顶后一位 |
| `### 第X部`（分类矩阵内 30 处） | `\subsubsection*{…}` + `\addcontentsline` | 只是 311 行分类表的行组标签，不占「节」号 |
| `▣ **【技能档案卡 xxx】**` + 字段表 | `\begin{skillcard}{xxx}` + `\skillfield{字段}{内容}` | 卡片转为带框环境，标题栏印「技能卡」 |
| `“…”`（含误用的 ASCII `"`） | 全角中文引号 `“”` | pandoc 会转成 ` `` `/`''` 西文引号，输出端已还原 |
| `> ▣ 【警示】…` | `\begin{warnbox}…` | 警示转砖红框 |

**手工编译也可以**，但必须用 XeLaTeX，且**至少两轮**：

```
xelatex main.tex
xelatex main.tex
```

### 为什么必须两轮

目录、页码、PDF 书签都写在上一轮生成的 `.aux/.toc/.out` 里。第一轮编译时这些文件还不存在，所以：

- 目录整页空白（`.toc` 是本轮才写出来的，本轮读不到）。首次编译时目录页会印一行红字提示，看到它说明再跑一轮就好。
- 封面、册分部页一度会缩到左上角、整页跑出纸外——那是 TikZ `remember picture` 要靠上一轮页面锚点定位。**现已改成 eso-pic 背景层 + 绝对坐标（纸张左下角为原点，单位 mm），第一次编译就位**，与轮数无关。

### 在编辑器里编译

TeXstudio / VS Code (LaTeX Workshop) 默认构建按钮常是 pdfLaTeX，会直接报 `Undefined control sequence: \xeCJKDeclareCharClass`。请把构建工具设为 **XeLaTeX**，并设为连续编译两次以上：

- TeXstudio：选项 → 构建 → 默认编译器选 XeLaTeX；或自定义命令 `xelatex -interaction=nonstopmode %.tex | xelatex -interaction=nonstopmode %.tex`
- VS Code：在 `settings.json` 里把 `latex-workshop.latex.recipes` 的第一项改成 xelatex 连跑两次

main.tex 开头有 `\RequireXeTeX`，引擎不对时会立刻报“XeTeX required”，不会再让你对着 `\xeCJKDeclareCharClass` 猜。

若源 Markdown 有修改，先重新生成章节文件再编译:

```
python tools/build_book.py
```

转换脚本内置校验: 自动编号与源文档编号一致性、特殊字符残留检查(未转义 `%`、残留 Markdown 标记等)。

## 排版规格

- 纸张 A4，版心内侧 2.5cm、外侧 2.9cm、上 2.7cm、下 2.9cm
- 正文五号宋体，行距 1.38 倍，首行缩进两字符
- 页眉: 外侧会标；偶数页印当前部名，奇数页印当前章名（章标题后由 `build_book.py` 注入 `\chmark`，页眉只取「　·」前的短名，避免代号与执行模式标签溢出）；页脚: 外侧页码，内侧署名“Dfrisc俱乐部文艺工作团”
- 警示框统一为砖红标题栏+浅红底，标题栏右侧标框号；跨页后自动补“警示（续）”
- 章末技能卡框为浅蓝底、藏青标题栏的框，标题栏左侧图标+卡名、右侧标框号；卡内十九个字段用悬挂缩进排（字段名藏青加粗定宽在左，内容左缘对齐），卡长约一页，跨页后自动补“技能卡（续）”
- 全书矢量绘图均为 TikZ 绘制；唯一位图是会标（300dpi 透明 PNG）
- 编译日志应满足: `Missing character` 0 条、`Overfull \hbox` 0 条
