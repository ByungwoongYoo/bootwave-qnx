# BootWave

**Can the display still start if storage never appears?** BootWave generates QNX 8.0 board support package (BSP) startup commands and System Launch and Monitor (SLM) configuration. A developer can find which prerequisite blocks an application before flashing the board. The replay runs on Windows with Python 3.12 and its standard library. It uses neither a board nor QEMU.

[Follow the hands-on lab](CODELAB.md) · [Inspect the example change](examples/after.json) · [Try the interactive report](https://byungwoongyoo.github.io/bootwave-qnx/?view=normal)

For offline use, open `docs/index.html` in a browser. The file includes all recorded cases.

## Run the comparison

Use Python 3.12 on Windows from the repository root. No packages or target hardware are needed for the host replay.

```powershell
python -B guard.py examples/before.json examples/after.json --html report.html --report report.json
```

**Exit 1 is the expected result for this example.** Open `report.html` locally. Both simulations mark the splash app ready at 1.14 s. With `/dev/ram0` missing, only the original app reaches readiness. The report traces the change to line 22 of the generated SLM XML. Removing one dependency in memory and replaying the same 15 cases resolves all three new failures in this example.

| Exit | Meaning for a build job |
| --- | --- |
| 0 | No new loss of target readiness in the tested cases |
| 1 | At least one previously working case now blocks the target |
| 2 | Invalid comparison or input/output error |

Guard compares the same services, launch order, paths, target and timing with changes to `requires`. It injects each single and paired readiness-path loss. It does not grade latency changes. A device path is a readiness signal only if the board actually guarantees that meaning.

## How much can a normal boot miss?

In a five-service model we enumerated 24 valid configurations and all 52 ways to add one allowed dependency without introducing a cycle. Of those changes, 28 left the simulated readiness times for the splash app and for all services unchanged. Eight of those 28 blocked the splash in at least one new fault case. The 780 before-and-after comparisons agreed with a separate check of which services the application needs. This measures coverage in the supplied model, not a field failure rate.

```powershell
python -B -m unittest -v test_guard test_impact
python -B sweep.py
```

[See exactly which dependencies varied](CODELAB.md#count-the-changes-that-a-normal-run-misses).

## Which other services are affected?

```powershell
python -B impact.py examples/before.json examples/after.json
```

The five paths give 32 possible sets of missing paths, including normal startup. The new dependency costs the splash app four previously working cases. No other service loses a case. Guard replayed three of the four. The fourth requires losing storage, serial and the logger path together. Add `--json` to see each service’s old and new prerequisites. This command exits 1 if **any** service loses a case, 0 if none do, or 2 on a comparison error.

How can the tool count cases without running every one? Start with two configurations that both pass normal startup. In this model every prerequisite is mandatory. A service remains ready exactly when all the path gates upstream of its readiness signal, including its own gate if present, remain available. BootWave follows the generated SLM edges to find those gates.

With `n` paths and `k` required gates, the other `n − k` paths can each be present or absent. This gives `2^(n − k)` working cases. Count the cases that work in both versions using the union of their required gates. Subtract that count from the original working count to find losses, or from the new count to find recoveries. The counts describe combinations, not probabilities. They assume permanent path loss, fixed timing and no resource contention, alternative routes or retries.

The tests replay all 32 subsets in each of the 24 small configurations and compare the counts for every service across all 52 edits. A separate test checks a 43-service graph with 40 path gates against a hand calculation. It counts the effects of one added dependency without enumerating the 2^40 combinations.

```powershell
python -B -m unittest -v test_impact.ImpactTests.test_40_independent_paths_and_shared_ancestors
```

## Generate and check the QNX files

The first part of the film uses `example.json`, with a later storage signal than in the Guard comparison.

```powershell
py -3.12 -B bootwave.py example.json --check example_output
py -3.12 -B bootwave.py example.json --check example_output --missing-path storage
py -3.12 -B verify.py
```

The second command leaves the files untouched. Look for these lines in the simulated replay.

```text
storage    MISSING /dev/ram0
splash     READY 1.14 s
logger     BLOCKED by storage
```

To see a configuration mismatch, change the display path in a copy and check the original output directory. If `changed.json` already exists, use a fresh filename throughout the example.

```powershell
py -3.12 -c "from pathlib import Path; p=Path('example.json'); Path('changed.json').open('x', encoding='utf-8').write(p.read_text(encoding='utf-8').replace('/dev/screen', '/dev/screen-v2'))"
py -3.12 -B bootwave.py changed.json --check example_output
```

Expect `DRIFT  bootwave.slm.xml:16` and exit code 1. The comparison is byte for byte, including line endings. Exit code 0 means the files matched, even if the requested simulation blocks a service. Use a separate output directory to inspect a new configuration.

```powershell
py -3.12 -B bootwave.py changed.json --output changed_output
py -3.12 -B bootwave.py changed.json --check changed_output
```

The generator writes four files without executing any service commands.

| File | Purpose |
| --- | --- |
| `bootwave.build` | Initial BSP launches and SLM invocation |
| `bootwave.slm.xml` | SLM components and readiness dependencies |
| `bootwave-ready.sh` | Path check with an exit status for SLM |
| `plan.json` | Required target files and simulated replay |

example.json is synthetic. Its /sbin and /usr/bin paths, demo applications, device readiness paths and times must be replaced with a reviewed board configuration. Declare the first useful application explicitly. ready_after_s is a model input, not a runtime delay instruction. launch_return_s models initial BSP command return time and the manual reference. For path checks BootWave rounds timeout_s up to tenths of a second for waitfor and gives SLM one extra second for the helper to exit. SLM starts its managed foreground processes through its own native machinery.

## Supported subset
- QNX 8.0 and explicit platform/per-service parallel-start permission.
- Absolute executable plus separate plain argument tokens. BootWave rejects raw shell commands, environment fields and modifiers.
- Independent initial BSP launches; gated dependency work belongs in the SLM phase.
- Screen: BSP self_daemon only, no ampersand. SLM programs must remain foreground; daemon behavior is a target integration responsibility.
- Paths use a separate helper. Explicit SLM exit-0 commands support one-shot setup such as if_up -p en0. BootWave cannot tell whether a plain /dev path actually represents a device.

## Runtime contract
Start slogger2 in the existing reviewed BSP before this fragment. Install the files listed in plan.json and all required shared libraries. runtime declares target paths; it does not verify those paths exist. In the example, install bootwave-ready.sh at /etc/bootwave-ready.sh and XML at /etc/bootwave.slm.xml. The shell is invoked explicitly, so the helper need only be readable by it. No if statement is embedded into the mkifs script language.

The external waitfor utility returns nonzero on timeout. The helper preserves failure and rechecks path existence before returning zero. XML gates use wait="exits" with expected 0; a dependent requires successful completion of its gate. SLM repair/stop and retry behavior belongs to native SLM. Initial BSP processes are not adopted or monitored; their meaningful, fresh readiness paths must be unique to the intended service. A path is not an application-health or stale-resource detector. This version does not modify an arbitrary existing buildfile or provide general environment, privilege or security-policy conversion.

## Verification
verify.py checks generated file bytes against current source, reads emitted BSP and XML, verifies dependency/exit contracts, and replays virtual readiness/failure events. manual_reference.slm.xml is a separately written same-workload SLM reference with the same shell success gate. example.json supplies the well-arranged manual blocking order. All three produce synthetic total 1.52 s / first useful 1.14 s; no speed advantage over these references is claimed. The A/B/C timing-reversal case reaches C at 1.2 s / total 4 s, while the old estimate-ordered blocking order totals 5 s. Missing paths and failed commands block descendants in the replay. These checks do not execute SLM or validate mkifs grammar.

The host demonstration uses Windows and Python 3.12. The intended target is a QNX SDP 8.0 board image with Screen and SLM. The next target milestone is to review the BSP boundary and file inventory, build the same artifacts with mkifs, run them under QNX 8.0 SLM, inject readiness and command failures, and measure the first useful application and total readiness against the manual and handwritten SLM references.

## Primary references

- <https://qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/s/slm.html>
- <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.building/topic/buildfiles/nto_script.html>
- <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/w/waitfor.html>
- <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.fastboot/topic/cscreen_optimizing-startup_configure_buildscript.html>
