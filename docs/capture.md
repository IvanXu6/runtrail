# Capture a real test run

[RunTrail](../README.md) · [简体中文](capture.zh-CN.md)

A receipt connects a test report to the files present around that run. Start before testing. If the test already finished without a receipt, you can still inspect its XML, but today's files cannot fill in yesterday's inputs.

## Practice in a separate copy

Use **PowerShell** in the RunTrail root with **Python 3.12** and **pytest 8.4.2** available as `python` and `python -m pytest` in your chosen environment. The included plan declares Python 3.12. The RunTrail CLI itself needs only Python 3.11+ and the standard library.

<details>
<summary>Optional setup for a new pytest environment</summary>

If Windows already has Python 3.12 and the `py` launcher, these commands make a new sibling environment, download pytest and its dependencies, and select that environment for the current PowerShell session only. Skip this step if pytest is ready.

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

The commands create a new sibling folder named `runtrail-practice`. Its parent must be writable. If it exists, use another name throughout. Read the [two small tests](../examples/right/payments/tests/test_refund.py) before running them. Only the middle step executes tests. The new XML stays outside the copied `payments` folder.

```powershell
New-Item -ItemType Directory -Path ../runtrail-practice -ErrorAction Stop | Out-Null
Copy-Item -LiteralPath examples/right/payments -Destination ../runtrail-practice -Recurse -ErrorAction Stop
python -B runtrail.py begin --en ../runtrail-practice/payments --plan examples/refund.plan.json --report ../runtrail-practice/refund.xml --out ../runtrail-practice/before.start.json
if ($LASTEXITCODE -ne 0) { throw 'Capture did not start.' }

Push-Location -LiteralPath ../runtrail-practice/payments -ErrorAction Stop
try {
    python -B -m pytest tests/test_refund.py --junitxml=../refund.xml
    $testExit = $LASTEXITCODE
} finally {
    Pop-Location
}

python -B runtrail.py seal --en ../runtrail-practice/payments --plan examples/refund.plan.json --start ../runtrail-practice/before.start.json --report ../runtrail-practice/refund.xml --exit $testExit --out ../runtrail-practice/refund.run.json
if ($LASTEXITCODE -ne 0) { throw 'No receipt saved.' }
python -B runtrail.py check --en --record ../runtrail-practice/refund.run.json --report ../runtrail-practice/refund.xml --plan examples/refund.plan.json --at A examples/left/payments --at B ../runtrail-practice/payments --out ../runtrail-practice/today.review.html
```

Look for **3 files** at the start, **2 passed** from pytest and **2 cases** with an empty `issues` list when sealing. Open `../runtrail-practice/today.review.html`. B is your fresh practice copy. A differs in `src/refund.py`. Keep `refund.run.json` alongside the newly created `refund.xml`. This XML differs from the synthetic one in `examples/` even if both report two passes.

## Adapt the plan

Make a separate copy of [refund.plan.json](../examples/refund.plan.json). The following fields describe the run you intend to capture.

| Field | What to put there |
| --- | --- |
| `title` | A recognizable label for this attempt. Use a new record for a rerun. |
| `command` | The exact command you plan to use. RunTrail stores this as text. Use consistent spelling and working-directory conventions. |
| `tests` | Unique JUnit IDs. A case with `classname="tests.test_refund"` and `name="test_full_refund"` becomes `tests.test_refund::test_full_refund`. Without a class, use the name alone. |
| `inputs` | Paths relative to each workspace, using `/`. List sources, tests, configuration and required lockfiles. Avoid overlapping paths, wildcards, links, secrets and generated caches. |
| `context` | A nonempty map of named conditions to text values. Declare the actual build, runtime and relevant dependencies. |
| `unknown` | Optional list of conditions you could not verify. An unresolved condition prevents a match. |

1. **Before** the test, use `begin` with the actual folder, approved plan, an unused XML path and a new start file. Keep all outputs outside the folders under review.
2. **Run** your trusted test command separately in that folder. Capture the real exit code immediately, including failures. Use the same plan and paths for `seal`. A receipt can record a failed attempt. Inspect its `issues`.
3. **Later**, supply the receipt, original XML and today's plan to `check`. When requests differ by folder, use `--for-plan LABEL PLAN` to replace the entire plan for that label. After edits, check again with a fresh output path.

### If the first capture stalls

- **Report already exists.** Choose a fresh path before `begin` and make the runner write there. Preserve prior reports.
- **Cases differ.** Inspect the runner's JUnit `classname` and `name`. For a new attempt, prepare a corrected plan before testing. Editing the old receipt would destroy the link to that run.
- **Unexpected file changes.** Tools sometimes write caches under the input folders. Check the listed paths and keep generated files elsewhere on the next run.
- **Size and format.** Each workspace can contribute up to 4,096 files and 256 MiB. Use UTF-8 JUnit XML up to 8 MiB with at most 2,000 unique cases. Keep host names, secrets and logs out of public examples. Some test runners include machine details in XML.

The checks compare two points in time. They cannot prove which command executed or rule out a temporary edit between captures.


## With a Node.js project

A test runner that writes JUnit XML can supply the report. With Node.js 24.22.3, we checked two top-level `node:test` cases using the built-in reporter. For example, for a trusted `review.test.mjs` in your own project, use this as the test step between `begin` and `seal`.

```sh
node --test --test-reporter=junit --test-reporter-destination=../tests.xml review.test.mjs
```

Use an unused XML path outside the project in both capture commands. Declare the actual source and test files in the plan. For a case named `keep_manual_selection` with `classname="test"` in the XML, use `test::keep_manual_selection`. Check the exact IDs against a prior report from your runner before preparing a new plan. Keep the original XML local. The reporter can include absolute source paths in each `file` attribute.
