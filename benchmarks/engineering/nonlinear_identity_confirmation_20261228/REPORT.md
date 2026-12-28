# Training-only coefficient reconstruction on 240 fresh datasets

**The primary comparison passed on x86-64.** On 96 dyadic or simple-fraction
datasets, the public fitter returned 91 models and refused five. For all 91,
testing nearby low-denominator coefficients and retaining a proposal only
when it reduced training error recovered an exact real-function identity.
The unmodified models and the offset-only alternative recovered none.

**Scope qualification.** The frozen generator's last regime differed from
the prose specification. Its 48 nominal near-grid cases used continuous
values. The numerical checker passed on the frozen code, but the run cannot
stand alone as complete qualification of the intended control. A separate
48-case test below uses actual near-grid inputs. The production library,
prior records and frozen runner remain unchanged.

## Complete paired results

The [protocol](PROTOCOL.md) and runner were published at
[7c84932](https://github.com/karlphillip/Genetik/commit/7c84932bca1ed0404dccb1656ccf4c2e399dc268)
before training. Each ID received a single public fit. The four arms share
that result. They use training rows alone to choose a candidate. The runner
saved all 240 fit responses with timings before decoding them, recorded
all 240 training decisions and verified them before assessment. No retries,
lost outputs, new invalids or lost baseline threshold hits occurred.

| Policy | Real identities / 240 | All splits ≤ 1e-24 | All splits ≤ 1e-12 | Training bits equal | All split bits equal | Standalone CPU (s) |
|---|---:|---:|---:|---:|---:|---:|
| A, original | 0 | 214 | 219 | 0 | 0 | 26.414 |
| Z, offset only | 0 | 214 | 219 | 0 | 0 | 27.079 |
| R, denominator ≤ 32 | 94 | 216 | 219 | 52 | 36 | 27.522 |
| D, hundredths | 45 | 217 | 219 | 23 | 15 | 27.349 |

Thresholds apply to MSE on each of training, interpolation and exterior
samples. Refusals count as misses. Each comparison of R against A and Z
had 91 wins, zero losses and five ties on the 96 primary cases. The
two-sided exact McNemar p-value was 8.08e-28 for each, or 1.62e-27 after
Holm adjustment. The five ties were all residual refusals, four on sine
products and one on cosine products. The tests concern these synthetic
draws and known families. They do not measure transfer to unfamiliar laws.

| Coefficients | Scheduled | Fit returned | R identities | D identities |
|---|---:|---:|---:|---:|
| Dyadic | 48 | 46 | 46 | 0 |
| Simple fraction | 48 | 45 | 45 | 0 |
| Hundredths | 48 | 45 | 3 | 45 |
| Continuous | 48 | 41 | 0 | 0 |
| Continuous with perturbation, labeled near_grid | 48 | 42 | 0 | 0 |

R changed 107 expressions. D changed 48. Both were scored against the
same exported original. Across 240 pairs R won 91, lost 42 and tied 107
against D. All 42 losses came from decimal cases. Neither arm lost any
original identity or threshold hit. The baseline had no identities to
lose, so that one guardrail was vacuous. R had three small exterior MSE
increases on decimal IDs 96000101, 96000141 and 96000177, all below
7e-28 after the change. There were none on the two continuous regimes.

| Family | Fits / 40 | R identities | D identities | A / R hits at 1e-24 |
|---|---:|---:|---:|---:|
| Log and radical | 38 | 17 | 8 | 38 / 38 |
| Exponential product | 40 | 17 | 8 | 40 / 40 |
| Sine product | 27 | 12 | 6 | 24 / 25 |
| Cosine product | 39 | 15 | 8 | 37 / 38 |
| Exponential sum | 40 | 17 | 8 | 40 / 40 |
| Nested | 35 | 16 | 7 | 35 / 35 |

### What the proofs mean

Each proof treats the parsed double as its exact rational value. For
example, ID 96000000 yielded the same real function in different orders.

```text
Target   0.3125*log(x0+1.1) + 0.8125*sqrt(x1+1.2) + 0.75
R        0.75 + 0.8125*sqrt(x1+1.2) + 0.3125*log(x0+1.1)
```

Only 102 of 128 training predictions agreed bit for bit in that case.
Overall, 36 of R's 94 proved identities matched all 640 predictions bit for bit
over all three splits. Finite agreement does not imply a uniquely identifiable law.
The second proof check used only associativity and commutativity of
addition and multiplication for 84 R and 40 D identities. Odd symmetry of
sine additionally sufficed for the remaining ten R and five D identities.
The interval checker disproved every other returned expression, including
125 R outputs. No mismatch was counted as disproof without a witness.

## Separate negative control

The old and new C++ generators both fell through to the continuous draw in
regime 4 before adding or subtracting 1e-10. I incorrectly described the
draw as dyadic in the frozen protocol. Even the nearest free coefficient
in that new regime was about 2.37e-6 from its closest allowed fraction,
well beyond the largest proposal radius of 1e-8. None of the 48 nominal
cases exercised the intended near-grid condition.

I published a [supplement](control/README.md) at
[65cf84f](https://github.com/karlphillip/Genetik/commit/65cf84f9b331425b1941d347de56a5d44ce7e96e)
before running 48 additional disjoint IDs. These bring the total to 288
datasets. The original denominators and comparisons are unchanged.
All 48 new targets were checked for exactly one perturbed dyadic.
The fitter returned 46 expressions and declined two. Every returned fit
generated a proposal for the wrong unperturbed law. The relative residual
gate rejected 45 of them. On ID 98000154 the wrong model passed admission
with relative residual 6.50e-13. Its training residual norm of 4.59e-12
was worse than the original 8.56e-16, so strict improvement prevented its
selection. Keep both tests in any follow-up.

No arm selected an expression canonically equal to the unperturbed law.
All selected models had interval counterexamples against the perturbed
target. Every arm hit 45/48 at 1e-24 and 46/48 at 1e-12. R changed 11
models. Its exterior MSE increased slightly on 98000079 and 98000153,
to 1.52e-30 and 1.37e-28. D had one increase on 98000039, to 3.74e-31.
No original threshold hit was lost. This check covers a single perturbation
size in noiseless data.

## Exploratory comparison

After observing the four-arm results I compared the saved R and D trials
using training residuals alone. Start with A, consider R trials followed by
D trials, and retain only strict improvements among admitted choices.
This requires no oracle labels and no new fitting. On the 219 returned
models the rule kept A 82 times, chose R 95 times and chose D 42 times.
It reproduced all 94 R identities and added 42 decimal identities, reaching
**136/240**. All 136 of the original returned candidates in the three
grid regimes led to proofs under that rule. The other 83 selected models
were disproved. The three-split 1e-24 count was 218. No simultaneous
implementation was timed. This is a post hoc comparison and needs fresh
confirmation before any API decision.

## Cost and reproducibility

GCC 14.2, strict binary64 flags, Python 3.12.16 and glibc 2.41 were used
on x86-64. R's incremental process CPU was 1.108 s, or **4.20%** of A,
within the 15% bound. Counting child CPU alone gives 2.79%. The difference
includes Python generation and process orchestration. Standalone costs
are attributed from one shared fit per ID. Physical CPU across training,
scoring and verification was 42.77 s on the original panel and 9.25 s
on the supplement. Corresponding elapsed stage totals were 43.39 and
9.11 s. These exclude compilation, tests, offline analysis and publication.
Peak fit child CPU was 0.2632 s and 0.2769 s respectively, below six seconds.
These measurements do not estimate Jetson speed.

[Reproduction](README.md) · [Primary results](evidence/primary_summary.json) ·
[Supplement results](evidence/control_summary.json) ·
[Per-stage costs](evidence/environment.json) · [Recount](evidence/audit.json)

The two gzip files in evidence contain strict JSON objects. The requests
and receipts arrays hold original JSON lines, including raw subprocess
bytes in hex. The training and per_id strings hold JSONL, with one line per
scheduled case. The individual decision files are byte-identical to their
respective training lines. During verification the same binaries replayed
the decisions, assessment and summaries without invoking the fitter.
To check the archive offline from this directory, run the following.

```bash
set -euo pipefail
sha256sum --strict -c SHA256SUMS
sha256sum --strict -c EVIDENCE.sha256
python3 -B audit_results.py | diff -u evidence/audit.json -
```

The offline check validates the raw bindings, selections, proof keys,
witnesses, summary and second proof check. It uses stored sample scores.
Run the native reproduction separately to measure them on another host.
No competitive dataset, public API, default or production code changed.
