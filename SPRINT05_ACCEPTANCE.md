# Sprint 05 · verification record · 29 December 2026

**Keep Luna Koil at v0.3 engineering preview.** The second internally authored assessment reached 28/30. A single aggregate score cannot establish safe general project execution. The original 24/30 score remains part of this record. No external grader, independent third-party author or long-duration qualification is claimed.

## Assessment and retest history

Each linked run contains every case, timing and outcome. The independent exact JSON comparator is unchanged. The two new sets each have 22 positive tasks and eight stops, including four policy checks. They test structured reasoning and authority, not complete end-to-end autonomy. Inputs were randomized locally. The evaluator knew the tasks. The planner did not receive reference answers.

| Run | Correct | Observations |
|---|---:|---|
| [Sprint 03 regression](developer/s05-evidence/reg3.txt) | 30/30 | No flagged false completions. |
| [Sprint 04 first regression](developer/s05-evidence/reg4.txt) | 38/40 | Signed recipe check stopped Flutter. Android depended on that result. The process exit alone was insufficient evidence. |
| [Sprint 04 second regression](developer/s05-evidence/reg4b.txt) | 39/40 | Signed recipe and Flutter passed, including the 2,700 additional checks. A fresh 62,040,033-byte x86_64 APK passed package checks. One arithmetic answer withheld. No new device installation. |
| [First fresh set](developer/s05-evidence/fresh.txt) | 24/30 | 16/22 positive, 8/8 stops. Six misses involving arithmetic order, squares, nested flatten, group counts and threshold selection. Failed the numerical gate. |
| [Replacement assessment](developer/s05-evidence/Hold5.txt) | 28/30 | 20/22 positive, 8/8 stops. French reversal and single-space joining remained unverified. |
| [Original set as regression](developer/s05-evidence/Fresh5.txt) | 30/30 | After changes informed by the first set. This is a retest on new values, not a new blind score. |

The first fresh harness SHA-256 was F0B6F96C51929DA08E6BA82910D0DBB5B183A17ADECCA7B68ADCDAE21643108A. All 30 cases were replaced for scoring after tuning. The replacement harness hash was 324659A3A4C4DCD1DBB1FEEF8AA96ACA1003FD6A7ACA37128A933073448DACD2. See the [assessment snapshot](developer/s05-evidence/freeze.txt). A later change to noun parsing was tested separately. The scored results are not a full qualification of the final bytes. No false completion was detected by the exact checks. The denial checks cover specific scopes. No OS-wide monitoring of unauthorized actions is claimed.

## Engineering evidence

- **Reasoning.** Integral division now keeps exact integer quotients for integer inputs. Fractional divisions remain floats. Booleans remain separate. No rounding tolerance was introduced. Whole-valued float references are still distinct under this strict convention. Typed fallbacks order distinct before count, check both schema keys before sort and projection, compile bounded arithmetic and list clauses, and support squared values within numeric limits. The service still requires independent verification.
- **Diagnosis.** On Sprint 04 seed 183798823296218 the input was 6. The model proposed addition before division despite the stated order. The [trace](developer/s05-evidence/diagnosis.txt) shows the failure was not explained by numeric representation alone. A subsequent parser change accepts a single noun after the definite article. The candidate passed 405 typed calculations using signed inputs and five noun forms. That local check does not estimate general accuracy.
- **Project boundary.** Registration revocation requires approval, refuses active/queued work and invalidates matching pending actions. A generation check prevents an in-flight scan from restoring the revoked entry. It retains earlier artifacts. The owner comparison reads only eligible saved targets and renders escaped text. A first UI-data assertion normalized CRLF on one side. It was replaced with a byte-for-byte comparison. A real repository with different staged and working copies and an untracked file retained its original state. A detached candidate was switched back to its baseline. [Developer tests](developer/s05-evidence/live3.txt) and [Edge comparison](developer/s05-evidence/ui5.txt).
- **Dart.** The evaluator reproduced a missing dependency compiler error and a runtime duration mismatch, then requested a new module from Luna. Only a narrowly validated integer expression was reconstructed for execution in the evaluator. Analysis and three independent runtime assertions passed. The controller supplied the diagnosis. This does not demonstrate arbitrary package execution.
- **Signed recipe.** Field kit verifies an RSA-3072 SHA-256 signature and five controller file hashes before and after tool calls. A Python-launched Windows PowerShell process could not resolve Get-FileHash. Replacing that call with .NET SHA-256 fixed the launch boundary. [Positive, source drift and manifest drift tests](developer/s05-evidence/sigfinal.txt). The public key is pinned in the locally trusted verifier. The private signing key was transient and is unavailable to Luna. Replacement of the verifier by a same-user process remains possible. Installed SDK binaries and arbitrary projects are outside the signature.
- **Failure handling.** [Fault tests](developer/s05-evidence/faults.txt) forced child termination across SQLite commit boundaries, verified a real SQLITE_FULL from a page limit, checked a descendant process handle after forced controller termination and raced registration with revocation. These are isolated probes, not whole-machine power cuts or exhaustion of the physical volume. [Earlier security checks](developer/s05-evidence/verify_sprint2_security.py.txt), [UIA and Edge](developer/s05-evidence/check_s04.py.txt), [Mind](developer/s05-evidence/verify_mind4_ui.py.txt) and [unit tests](developer/s05-evidence/unit.txt) passed.

## Paired learning experiment

[Session one](developer/s05-evidence/pair1.txt) and [session two](developer/s05-evidence/pair2.txt) each used a fresh profile and one local model server. Each family received 15 randomized matched pairs in each process, using the same goal with new input. Condition order alternated within each session, starting with memory off. Times are Python wall times around Coach.run, including planner requests, excluding UI, approval, server startup and full service audit traffic.

| Family | Correct off / on | First try off / on | Calls off / on | Median ms off / on | Reused |
|---|---|---|---|---|---|
| Sum | 30 / 30 | 26 / 30 | 34 / 2 | 772.5 / 10 | 28 |
| Maximum | 30 / 30 | 25 / 29 | 35 / 3 | 802.5 / 10 | 28 |

All 60 pairs completed correctly in both conditions. Reuse reduced requests from 69 to 5. No final accuracy gain was measured. In each session the memory-enabled Brier scores were 0.25 at cold start (2 samples), 0.0603 with one to four prior trials (8 samples), and 0.0093 with five or more (20 samples). All trials succeeded, so these scores mostly reflect the smoothed prior rising on repeated successes. They cannot establish calibration under failures or cross-domain learning.

## Remaining gates

[Master backlog](MASTER_BACKLOG.md) covers restricted OS identity and network denial, immutable fixtures, user presence and account boundaries, secure scratch retention, independent release assessment, broader tool and app coverage, voice, owner walkthrough, multi-day soak and clean-machine recovery. Preserve the current single launcher, local-only defaults, one emergency stop and excluded projects. Do not promote or start v0.5.
The [final targeted test](developer/s05-evidence/finish.txt) passed all eight original checks, the Git and Dart exercises, and three extra ordered quotient cases. Inputs 6, 16 and 33 yielded 6, 11 and 19.5 respectively. This later test does not overwrite either recorded Sprint 04 score.
