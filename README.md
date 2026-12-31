# RunTrail

[简体中文](README.zh-CN.md) · [Capture a test run](docs/capture.md) · [Agent skill](SKILL.md) · [Provenance](NOTICE.md)

**Two folders called `payments`. Yesterday's refund tests passed. Which copy still matches?**

RunTrail checks today's files against a record saved around a test run. It shows where the inputs changed, which cases the original report covers and what you still need to check before continuing.

![A rejects a full refund because it uses a strict less-than comparison. B allows equality and its file matches the recorded hash.](docs/refund-en.svg)

The two versions of `refund.py` in [A](examples/left/payments/src/refund.py) and [B](examples/right/payments/src/refund.py) differ by one `=`. That changes whether the customer can get all 4,200 cents back. The illustration uses the supplied code. RunTrail saves file fingerprints, so it can identify a changed file even when the old source is gone. Recovering the old line requires a copy or backup.

## Try it in a browser

Download and extract the repository. Open [index.html](index.html) locally in a recent Edge or Chrome and select **EN**. The page contains four fictional snapshots. No installation or account is needed for this tour.

| Select | What to look for | Next step |
| --- | --- | --- |
| **Refund** | B matches the recorded files and both debug cases. A differs at `src/refund.py`. | Open **Evidence** to see the two test names and the report fingerprint. |
| **Release** | B still has the same files. The request adds a charge test and changes the build variant. | Choose **Details** on row B. This run covers neither copy for release. |
| **No XML** | B's files still match, but the original report is missing. | Recover the XML before using the old result. |
| **One case** | The original suite failed. The zero-refund case passed. | Check what the report says about that case before deciding whether a new run is needed. |

Choose A under **Refund** to see the rerun advice. **Save review** downloads a JSON snapshot that **Open review** can read. **Export handover** creates a Markdown note for another person. Your choice never switches folders or changes the finding.

**Which JSON goes where?** Open a saved `.review.json` in the browser. A `.run.json` belongs to `check --record` below. Use the CLI for a fresh scan.

## Check two folders from disk

Use **Python 3.11+** in the repository root. RunTrail uses the standard library. The commands below read the included folders, save a review, then record a decision to work in A. Use fresh output names.

```sh
python -B runtrail.py check --en --record examples/refund.run.json --report examples/refund.xml --plan examples/refund.plan.json --at A examples/left/payments --at B examples/right/payments --out refund.review.html
python -B runtrail.py open refund.review.html --en --choose A --note "Retest full refunds" --out saved.review.json
python -B runtrail.py open saved.review.json --en --json
```

**The recorded match is B. Your choice is A.** The summary has `assessment.matching` equal to `["B"]` and `review.selected` equal to `"A"`. In A, inspect the change and retest full refunds. Open `refund.review.html` locally and import `saved.review.json` to see that decision. To check again after changes, rerun `check` with a fresh output name. `open` replays a saved snapshot.

### See the line that changes the outcome

If Git is installed, compare these two sample files without changing them. They can live in separate repositories or have no history at all.

```sh
git -c core.autocrlf=false --no-pager diff --no-index --no-ext-diff --no-textconv -- examples/left/payments/src/refund.py examples/right/payments/src/refund.py
```

A requires `requested < charged`. B accepts `requested <= charged`. Only B allows a full refund of 4,200 cents. Exit code 1 means the files differ. For your own code, confirm that you may read both files and check the paths first. A fingerprint alone cannot recover an old line.

**Testing a release build?** Compare the [requested plan](examples/release.plan.json) with [the two tests present in B](examples/right/payments/tests/test_refund.py). The plan also asks for `test_small_charge`. Find a copy that contains that case and confirm its release settings before running all three. Running the existing two again still leaves that question open.

### Bring your own project

| Argument | What to supply |
| --- | --- |
| `--record` | The `.run.json` receipt saved by `seal` at test time. |
| `--report` | The original JUnit XML from that run. Keep it alongside the receipt. |
| `--plan` | Today's requested tests, command, file scope and declared conditions. Start from [this plan](examples/refund.plan.json). |
| `--at` | A distinct label and a local folder for each copy. Use 1–8 folders. |
| `--out` | Optional new `.review.html` or `.review.json` outside all checked folders. Omit it for terminal output only. |

**Only have a chat message or an old XML?** Those cannot tell you which files existed at test time. [Capture your next run](docs/capture.md) with `begin`, your own test runner and `seal`. The walkthrough includes a real two-test pytest run in a disposable folder. If you just need today's answer and reruns are cheap, run the tests directly in the intended folder.

## One case passed in a failing suite

Choose **One case** in the offline page or run the following command.

```sh
python -B runtrail.py check --en --record examples/failed.run.json --report examples/failure.xml --plan examples/zero.plan.json --at A examples/left/payments --at B examples/right/payments --json
```

The verified `failure.xml` shows that `test_zero_is_rejected` passed in the original run. The failure, `test_full_refund`, falls outside today's request. This answers a historical question. This check runs no tests. The record leaves both copies without evidence of a full suite pass.

Each `assessment.rows[].caseHistory` groups the requested IDs by `passed`, `failed`, `skipped`, `unknown` or `absent`. `otherFailures` lists failures outside this request. Missing or conflicting XML yields `null`. An `absent` ID is missing from a verified report.

## Decide what to check first

| Situation | First step |
|---|---|
| Missing or mismatched XML | Locate the filename in `expectedReport`. Confirm the full SHA-256 and check again. |
| A requested case failed | Check the original errors for the folder's `caseHistory.failed` IDs. |
| Extra case requested | Check IDs and filters against `caseHistory.absent`. Confirm that the next report includes actual runs of those cases. |
| Changed conditions or test scope | If `rerunTarget` is set, confirm its declared conditions before rerunning there. It identifies a candidate that preserves the recorded files. If ambiguous, review `toConfirm` or choose among `rerunOptions`. |

These fields live in `assessment` in the `--json` output. `overview` covers all folders. `byFolder` gives the next step for each. `review.selected` records the operator's choice. Reopening a 1.0.0 or 1.0.1 review preserves its original advice and timestamp. Use `check` to assess current files with the new rules.

## What a match means

A match covers the declared files, requested cases, recorded command and stated conditions. A successful `check` command can return zero matches. Inspect the result before relying on it. Several copies may match. Keep all of them visible. The historical execution location, changes reverted between captures, unlisted dependencies and live services remain unverified. The caller supplies the exit code. Keep the receipt and XML in a trusted location.

The CLI reads the files on disk. Unsaved edits and the Git index are outside its view. It works locally and never starts the recorded command. Commands, case IDs, relative paths, notes and raw XML can contain sensitive details. Inspect them before sharing. Only open trusted HTML in a browser. For record search and structured results, see the [read-only agent example](SKILL.md).

## Verify the package

From the repository root, check the runtime, generated examples and tests.

```sh
python -B runtrail.py doctor --json
python -B tests/generate.py
python -B tests/check.py
```

Optional with Node.js 22, `node tests/view.mjs` checks interface state and serialization in memory. Browser layout and downloads require a separate check.

## Use with a coding agent

Keep this repository together. Point the agent to [SKILL.md](SKILL.md) or place the extracted `runtrail` folder inside the skills directory used by your agent. The CLI reads the files named in the plan. Review the paths before using a plan from another person. Try this request with the included example.

> Check both copies of payments against the refund receipt and its JUnit report. Which file differs? Where would you start if the request changed to the release build? Leave both folders untouched.

## License

[MIT](LICENSE).
