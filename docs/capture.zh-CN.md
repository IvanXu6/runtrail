# 第一次留测试记录

[回到 RunTrail](../README.zh-CN.md) · [English](capture.md)

一份测试记录把原报告和测试前后的文件联系起来。要在测试前开始记录。已经跑完却只剩 XML 时，仍能查看用例结果，无法用今天的文件反推当时的版本。

## 先在练习副本跑一次

在 RunTrail 根目录打开 **PowerShell**，选择已有 **Python 3.12 和 pytest 8.4.2** 的环境。下面的练习会用到 `python` 和 `python -m pytest`。随附的计划声明了 Python 3.12。平时只用 RunTrail 核对目录，Python 3.11 及以上的标准库就够了。

<details>
<summary>可选 · 尚未安装 pytest</summary>

若已安装 Windows Python 3.12 和 `py` 启动器，可以在上一级新建独立环境。下面会从软件包索引下载 pytest 及其依赖，环境路径只在当前 PowerShell 窗口生效。已准备好 pytest 时跳过。

```powershell
if (Test-Path -LiteralPath ../runtrail-tools) { throw 'Choose a new environment folder.' }
py -3.12 -m venv ../runtrail-tools
if ($LASTEXITCODE -ne 0) { throw 'Environment setup failed.' }
../runtrail-tools/Scripts/python.exe -m pip --isolated --disable-pip-version-check install --no-cache-dir --only-binary=:all: pytest==8.4.2
if ($LASTEXITCODE -ne 0) { throw 'pytest setup failed.' }
$env:Path = (Resolve-Path ../runtrail-tools/Scripts).Path + ';' + $env:Path
python -B -m pytest --version
```

</details>

命令将在上一级新建 `runtrail-practice`，需要有写入权限。若已存在，请统一换个新名字。先读一遍[两条练习测试](../examples/right/payments/tests/test_refund.py)。只有中间一步会运行测试。新报告存放在复制出来的 `payments` 目录之外。

```powershell
New-Item -ItemType Directory -Path ../runtrail-practice -ErrorAction Stop | Out-Null
Copy-Item -LiteralPath examples/right/payments -Destination ../runtrail-practice -Recurse -ErrorAction Stop
python -B runtrail.py begin ../runtrail-practice/payments --plan examples/refund.plan.json --report ../runtrail-practice/refund.xml --out ../runtrail-practice/before.start.json
if ($LASTEXITCODE -ne 0) { throw 'Capture did not start.' }

Push-Location -LiteralPath ../runtrail-practice/payments -ErrorAction Stop
try {
    python -B -m pytest tests/test_refund.py --junitxml=../refund.xml
    $testExit = $LASTEXITCODE
} finally {
    Pop-Location
}

python -B runtrail.py seal ../runtrail-practice/payments --plan examples/refund.plan.json --start ../runtrail-practice/before.start.json --report ../runtrail-practice/refund.xml --exit $testExit --out ../runtrail-practice/refund.run.json
if ($LASTEXITCODE -ne 0) { throw 'No receipt saved.' }
python -B runtrail.py check --record ../runtrail-practice/refund.run.json --report ../runtrail-practice/refund.xml --plan examples/refund.plan.json --at A examples/left/payments --at B ../runtrail-practice/payments --out ../runtrail-practice/today.review.html
```

开始时会看到 `files` 为 **3**，pytest 返回 **2 passed**，最后 `cases` 为 **2**，`issues` 为空。打开 `../runtrail-practice/today.review.html`。B 是刚才跑过测试的练习副本，A 的 `src/refund.py` 与它不同。把 `refund.run.json` 和新生成的 `refund.xml` 一起留好。两份报告即使都写着两项通过，也不能拿 `examples/` 里的合成 XML 代替这次的原件。

## 换成自己的测试

另存一份[样例计划](../examples/refund.plan.json)，按准备运行的实际内容填写。

| 字段 | 填写方法 |
| --- | --- |
| `title` | 一眼能认出这次尝试的标题。重跑时另留一条记录。 |
| `command` | 本次计划使用的完整命令。RunTrail 把它作为文本保存。请保持命令写法和启动位置一致。 |
| `tests` | JUnit 用例标识不能重复。例如 XML 里 `classname="tests.test_refund"`，`name="test_full_refund"`，这里填 `tests.test_refund::test_full_refund`。没有类名时只填用例名。 |
| `inputs` | 从每个工作目录算起，用 `/` 分隔。列出源码、测试、配置和必要的依赖锁文件。避开重叠路径、通配符、链接、密钥和自动生成的缓存。 |
| `context` | 至少填一项，值用文字。写明实际构建版本、运行环境和相关依赖。 |
| `unknown` | 可选。列出尚未核实的条件。有未确认项时，工具会保留疑问。 |

1. **测试前**，用 `begin` 指定实际目录、确认过的计划、尚不存在的 XML 路径和新记录文件。所有输出放在待核目录外。
2. **测试时**，自己在该目录运行可信的测试命令，立刻保存真实退出码，包括失败时的返回值。再用相同计划和路径执行 `seal`。失败尝试也能留记录，记得看 `issues`。
3. **接手时**，向 `check` 提供那次的记录、原始 XML 和今天的计划。若两份目录要求不同，用 `--for-plan LABEL PLAN` 为某个标签指定完整计划。文件再有改动时，换新输出名重新核对。

### 第一次用容易卡住的地方

- **报告已存在。** 在 `begin` 之前另选新路径，让测试程序写到那里，保留上一轮报告。
- **用例名不符。** 对照 JUnit 的 `classname` 和 `name`，准备下次运行的计划。保留旧记录，避免改掉原始依据。
- **测试前后文件变了。** 有些程序会向源码目录写缓存。先核对变化路径，下次把生成文件放到输入范围外。
- **大小与格式。** 每份目录最多 4,096 个文件，合计不超过 256 MiB。JUnit XML 用 UTF-8，最多 8 MiB、2,000 个不同的用例。有些测试程序会在 XML 中写入机器名。公开材料里请排除真实机器信息、密钥和日志。

工具只看测试前后两个时点。它无法独立证明当时执行了哪条命令，也无法发现中途改动又还原的内容。


## 换成 Node.js 项目

测试工具能写出 JUnit XML 就可以试。我们用 Node.js 24.22.3 内置的报告功能，实际跑过两个顶层 `node:test` 用例。假设你的项目有可信的 `review.test.mjs`，把下面一行放在 `begin` 和 `seal` 之间作为测试步骤。

```sh
node --test --test-reporter=junit --test-reporter-destination=../tests.xml review.test.mjs
```

两次采集都指定项目外同一个没用过的 XML 路径。在计划里列出真实源码与测试文件。如果 XML 中一条用例名为 `keep_manual_selection`、属性为 `classname="test"`，计划就写 `test::keep_manual_selection`。可以对照同一测试工具以往的报告核对命名。原始 XML 请留在本地，这种报告的 `file` 属性可能带有源码绝对路径。
