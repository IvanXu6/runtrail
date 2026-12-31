# RunTrail · 验在哪

[English](README.md) · [第一次留测试记录](docs/capture.zh-CN.md) · [Agent 用法](SKILL.md) · [来源与运行环境](NOTICE.md)

**昨天退款测试过了，今天打开两份都叫 `payments` 的目录。哪份还和当时一样？**

RunTrail 把测试前后留下的记录和今天的文件逐一核对。接手的人能看到哪份代码变了、原报告测了哪几项、继续前还缺什么。

![A 用小于号，不能退回全部款项。B 多了一个等号，允许全额退款，文件也与测试记录相符。](docs/refund-zh-CN.svg)

打开 [A 的源码](examples/left/payments/src/refund.py)和 [B 的源码](examples/right/payments/src/refund.py)，两者只差一个 `=`。实收 4,200 分时，这个等号决定能否退回全部 4,200 分。图中代码来自随附样例。RunTrail 保留的是文件指纹，可以指出哪个文件变了。想找回原来那行代码，还需要旧副本或备份。

## 先用浏览器试一次

下载并解压仓库，在本机用新版 Edge 或 Chrome 打开 [index.html](index.html)。页面自带四份合成示例，无需安装或登录。

| 点这里 | 你会看到什么 | 下一步 |
| --- | --- | --- |
| **退款调试版** | B 与调试版两条退款用例的记录相符。A 的 `src/refund.py` 变了。 | 点“查看记录”，核对用例名和原报告的指纹。 |
| **改问发布版** | B 的文件没变，但这次换了构建版本，还多问了一条收款用例。 | 点 B 的“查看详情”。旧记录无法覆盖两份目录的发布版要求。 |
| **缺原报告** | B 的文件仍相符，原始测试报告却不在手上。 | 先找回当时的 XML，才能核实结果。 |
| **只问零元** | 整套测试有失败，零元退款这一条通过了。 | 先看这条当时的记录。要确认今天的结果，再单独跑。 |

回到“退款调试版”，试着选 A，看看重跑提示。“保存核对单”会下载 JSON，之后用“打开核对单”继续看。“导出交接说明”会生成给同伴读的 Markdown。选择目录只记下你的决定，核对结果和工作目录都不会变。

**两种 JSON 各在哪儿用？** `.review.json` 是浏览器能重开的核对单。`.run.json` 是给下方 `check --record` 用的测试记录。要重新读取目录，请用命令行。

## 从磁盘重新核对两份目录

在仓库根目录打开终端，使用 **Python 3.11 或更高版本**。RunTrail 只用标准库。下面会读取随附的两个目录、生成核对网页，再记下“继续在 A 工作”的决定。每次输出都要用新文件名。

```sh
python -B runtrail.py check --record examples/refund.run.json --report examples/refund.xml --plan examples/refund.plan.json --at A examples/left/payments --at B examples/right/payments --out refund.review.html
python -B runtrail.py open refund.review.html --choose A --note "重测全额退款" --out saved.review.json
python -B runtrail.py open saved.review.json --json
```

**核对相符的是 B，你选择继续的是 A。** 摘要里 `assessment.matching` 仍为 `["B"]`，`review.selected` 则为 `"A"`。在 A 继续之前，先核对变化，再重测全额退款。双击 `refund.review.html`，导入 `saved.review.json`，就能看到这条决定。文件又改过时，换个新输出名重新运行 `check`。`open` 只回看保存时的结果。

### 找出会改变结果的那一行

如果装了 Git，用下面的只读命令查看这两个样例文件。它们可以在不同仓库里，也可以没有版本历史。

```sh
git -c core.autocrlf=false --no-pager diff --no-index --no-ext-diff --no-textconv -- examples/left/payments/src/refund.py examples/right/payments/src/refund.py
```

A 的条件是 `requested < charged`，B 允许 `requested <= charged`。所以请求退还全部 4,200 分时，只有 B 接受。这里退出码 1 表示文件有差异。换成自己的代码时，先确认有权读取两份文件，核对路径后再比较。只剩旧指纹时，需要另找备份才能还原原文。

**想验发布版？** 看[本次计划](examples/release.plan.json)和 [B 实际包含的两条测试](examples/right/payments/tests/test_refund.py)。计划多了一条 `test_small_charge`，这份目录还没有它。先找到包含该用例的版本并确认发布配置，再运行三条测试。只重跑现有两条仍回答不了这个问题。

### 换成自己的材料

| 参数 | 换成什么 |
| --- | --- |
| `--record` | 测试结束时由 `seal` 保存的 `.run.json`。 |
| `--report` | 那次运行的原始 JUnit XML，和测试记录一起保管。 |
| `--plan` | 今天要测的用例、命令、文件范围和运行条件。可从[样例计划](examples/refund.plan.json)改起。 |
| `--at` | 每份目录各给一个不同的标签和本地路径，可核对 1–8 份。 |
| `--out` | 可选。在所有待核目录外指定一个新的 `.review.html` 或 `.review.json`。省略时只在终端显示结果。 |

**手里只有聊天记录或一份旧 XML？** 这些材料无法还原测试时的文件指纹。可以从[下一次测试开始留记录](docs/capture.zh-CN.md)。教程会带你用 `begin`、自己的测试程序和 `seal`，在练习目录跑完两条真实的 pytest 测试。如果只关心现在能不能通过，重跑又很快，直接在准备继续的目录里测就好。

## 一条通过，一条失败，怎么查其中一条？

在离线页点「只问零元」，或从项目目录执行下面这条命令。

```sh
python -B runtrail.py check --record examples/failed.run.json --report examples/failure.xml --plan examples/zero.plan.json --at A examples/left/payments --at B examples/right/payments --json
```

核过原件 `failure.xml` 后，可以查到 `test_zero_is_rejected` 当时通过。失败的是本次范围外的 `test_full_refund`。这能回答上次发生了什么。这次核对没有执行测试，两个目录都不能沿用整套结果。

每个目录的 `assessment.rows[].caseHistory` 按请求列出当时通过、失败、跳过、结果不明和未收录的用例。`otherFailures` 单列本次范围外的失败。缺少原件或报告不符时，`caseHistory` 为 `null`。`absent` 则表示在核对过的原报告里找不到该用例。

## 接手者先做什么

| 看到的情况 | 第一步 |
|---|---|
| 拿错报告或没有原件 | 按 `expectedReport` 的文件名查找，核对完整 SHA-256，再用原件检查。 |
| 今天问的用例曾失败 | 按该目录的 `caseHistory.failed` 去原 XML 查错误。 |
| 今天多问了一项 | 按 `caseHistory.absent` 核对用例名和筛选条件，确保重测报告真的包含并执行了缺项。 |
| 条件或测试范围改变 | 若 `rerunTarget` 有值，先确认目标条件与这份目录的声明一致，再考虑在这里重跑。它只表明该目录在可比较的候选中保留了原文件。若无法唯一判断，核实 `toConfirm` 或在 `rerunOptions` 中选择。 |

上表字段位于 `--json` 结果的 `assessment` 内。`overview` 给整体建议，`byFolder` 给各目录的下一步。`review.selected` 保留人的决定。重开 1.0.0 或 1.0.1 旧单时保留原建议和记录时间，想按新规则核对当前目录请重新执行 `check`。

## “相符”能说明什么

相符只覆盖声明的文件、用例、命令和运行条件。`check` 成功执行后也可能找不到任何相符目录，请看实际结果。多份目录可能同时符合，请保留所有选项。记录无法确认当时究竟从哪个目录启动，也无法发现两次采集之间改了又改回的内容、遗漏的依赖或外部服务的实际状态。退出码由调用者提供。请在可信位置保管记录和原报告。

核对在本机完成，只看已存到磁盘的文件。编辑器里未保存的修改和 Git 暂存区不在核对范围内。RunTrail 不会执行记录里的命令。命令、用例名、相对路径、备注及原始 XML 都可能涉及隐私，分享前先检查。浏览器只打开来源可信的 HTML。需要检索多次记录或读取结构化结果时，可参照 [Agent 只读示例](SKILL.md)。

## 验证工具

在仓库根目录检查运行环境、自带示例和项目测试。

```sh
python -B runtrail.py doctor --json
python -B tests/generate.py
python -B tests/check.py
```

可选用 Node.js 22 运行 `node tests/view.mjs`，在内存里检查界面状态及保存格式。实际浏览器排版和下载需要另测。

## 让编程助手接手

保留整个目录，把 [SKILL.md](SKILL.md) 交给助手阅读。支持本地技能的助手也可以把解压后的 `runtrail` 整个目录放入自己的技能目录。先看清计划允许读取哪些文件。可以用随附的例子这样问。

> 对照退款测试记录和 JUnit 报告，核对两份 payments 目录。哪个文件变了？如果要改测发布版，先去哪里查？两份目录都别动。

## 许可

[MIT](LICENSE)。
