# Where did 159 upstream refusals occur?

The coefficient guard can refine a returned model. On the two archived panels it received 610 models from 769 scheduled cases. This retrospective audit examines the other 159 before the guard. It runs no solver, generates no data and changes no library code.

**108 of the 159 refusals had at least one fitted start whose support matched the target under the restricted checker.** In 96 of those cases at least one matching fit consumed its full 128 loss attempts. These are counts of datasets. The cap observation alone cannot distinguish slow convergence, poor initialization, ill-conditioning or a mismatch hidden by the support check.

| Archived cohort | Cases | Refused | Outside library | Missed shortlist | Shortlisted, never fitted | Matching fit at 128 | All matching fits below 128 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Historical N | 241 | 75 | 16 | 4 | 2 | 41 | 12 |
| Historical transfer T | 257 | 75 | 16 | 1 | 10 | 48 | 0 |
| Historical direct B | 15 | 0 | 0 | 0 | 0 | 0 | 0 |
| Confirmation N | 256 | 9 | 0 | 1 | 1 | 7 | 0 |
| Total | 769 | 159 | 32 | 6 | 13 | 96 | 12 |

B is the upstream nonlinear-pair fit. After B declines, T tries two single terms and six pairs. N preserves those starts and conditionally adds a ninth fit without an outer intercept. The 15 direct B returns never entered the T screen. The historical N slice contains enriched stress and regression controls. These totals describe the records and cannot estimate a general failure rate.

## Interpretation

The archived checker expands expressions with exact rational coefficients for the parsed literals. Its support function retains variables, products, multiplicities and nonlinear operator nesting. It erases coefficient values and constant-only terms, including offsets inside call arguments. A match permits investigation. It cannot certify parameter reachability, identifiability or identity. A mismatch can miss alternative representations.

For each refusal, intersect the target support with the 1,152 main terms crossed with 45 side terms or an absent side. Then check the 32 single and 128 pair shortlist entries and the actual starts. The sorted categories in the table are mutually exclusive. The code cross-checks the library indices against the literal expressions submitted to the fitter and verifies the recorded attempt totals. The 32 absent cases comprise 24 `triple_sin` and eight `nested_sum` targets. This finding applies to the bounded library only.

**An offset is often genuine.** Of 108 cases with matching starts, 56 targets have a nonzero constant term at the root after expansion. On N alone that is 41 of 60. All 41 are in the historical N slice. All 12 below-cap cases also have that term. Using the target is appropriate for this offline diagnosis only.

The older T archive offers a paired diagnostic. Of its 75 refusals, 73 had an eligible pair at the 128-attempt cap in slots 3 through 7. We checked the recorded Z arm at the first such slot, matching the start tree after deleting just the additive intercept. In 27 of 73 cases its recorded relative residual was at most 1e-12. All 27 were zero-offset targets. This is a retrospective comparison of archived trial scores. It does not establish that a live retry would return a proved equation.

**Next hypothesis.** Solve for the bounded additive intercept analytically during each nonlinear iteration. This removes one search dimension while permitting genuine offsets. The [proposed Jetson task](JETSON_TASK.md) specifies a comparison on one historical cohort. No performance or recovery claim for that method has been tested here.

## Reproduction

Use a checkout of this evidence branch with Git, Python 3.12 and SymPy. From the repository root, fetch the five pinned sources if absent. The manifest fixes the Git revision, source path and SHA-256 for each of the 12 inputs. Each ID and training input digest occurs only once across the 769 records. The script runs the pinned algebra module only after verifying all input digests.

```bash
set -euo pipefail
d=benchmarks/engineering/guarded_upstream_attribution_20261230
python3 -B - "$d/inputs.json" <<'PY'
import json, subprocess, sys
for src in json.load(open(sys.argv[1]))["sources"].values():
    obj = src["rev"] + "^{commit}"
    if subprocess.run(["git", "cat-file", "-e", obj], stderr=subprocess.DEVNULL).returncode:
        subprocess.run(["git", "fetch", "--no-tags", "origin", "refs/heads/" + src["branch"]], check=True)
    subprocess.run(["git", "cat-file", "-e", obj], check=True)
PY
tmp=$(mktemp -d)
python3 -B "$d/attribute.py" "$tmp/replay"
cmp "$tmp/replay/summary.json" "$d/summary.json"
cmp "$tmp/replay/refusals.csv" "$d/refusals.csv"
```

[Per-refusal rows](refusals.csv) use one-based slot numbers. Space-separated attempt counts align with those slots. Blank fields denote inapplicable observations. The Z column refers only to the older T cohort. [Summary](summary.json) includes the incumbent baseline before guarded refinement. [Input manifest](inputs.json) pins both original run archives, both ambiguity investigations and the public API ARM64 scoring records. Replaying a dataset on another architecture adds no independent observations.
