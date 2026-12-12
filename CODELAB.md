# Find a hidden display dependency in a QNX 8.0 startup configuration

A file logger needs storage. A splash screen may not. In this lab you will trace one change that makes both applications wait for the same device, even though their normal startup times give no warning.

Use Windows, Python 3.12 and a fresh copy of [the repository](https://github.com/ByungwoongYoo/bootwave-qnx). Run the commands in PowerShell at the repository root. The exercise generates QNX files on the host. It needs no board, QNX installation or external Python packages.

## Predict the result

Compare [before.json](examples/before.json) and [after.json](examples/after.json). The splash screen used to require only `screen`. Now it also requires `storage`. In both files, storage is ready at 0.32 s and Screen at 0.74 s. The splash takes another 0.40 s.

Which version reaches the splash screen first? Which one can still do so if `/dev/ram0` never appears?

## Run both versions with identical faults

```powershell
python -B guard.py examples/before.json examples/after.json --report report.json --html report.html
$LASTEXITCODE
```

Open `report.html` in a browser. Expect exit code **1** in PowerShell. The normal run ties at 1.14 s. Each configuration has five readiness paths. Guard removes them one at a time, then in all ten pairs. The modified splash app fails in three previously working cases. Find the single missing path common to all three before reading on.

## Follow the evidence into SLM

Generate the actual candidate files and look inside the splash component.

```powershell
python -B bootwave.py examples/after.json --output candidate_files
Select-String -Path candidate_files/bootwave.slm.xml -Pattern 'name="splash"' -Context 0,5
```

Line 22 in this example adds the following prerequisite.

```xml
<SLM:depend state="session">bw_ready_storage</SLM:depend>
```

Find the `bw_ready_storage` component in the same file. It runs a helper that waits for `/dev/ram0` and checks that the path exists. The SLM configuration waits for a successful exit. The early driver can therefore have started while the splash application still cannot launch.

The [QNX 8.0 SLM reference](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/s/slm.html) describes the dependency and exit conditions. The [QNX boot guide](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.fastboot/topic/cscreen_optimizing-startup_configure_buildscript.html) explains why the startup order of Screen matters and why board constraints must be checked.

## Test a repair without editing the board configuration

First check whether the splash actually reads from that storage device. If it does, deleting the dependency can introduce a different failure. For this exercise, assume the splash assets are in the boot image. Make a fresh copy with only that dependency removed.

```powershell
$c = Get-Content -Raw examples/after.json | ConvertFrom-Json
$s = $c.services | Where-Object { $_.id -eq 'splash' }
$s.requires = @('screen')
$c | ConvertTo-Json -Depth 12 | Set-Content -Encoding UTF8 fixed.json
python -B guard.py examples/before.json fixed.json --html fixed.html
$LASTEXITCODE
```

Expect **0** new failures and exit code **0**. Generate the repaired files, then compare them with the original configuration. In this example all four files should match.

```powershell
python -B bootwave.py fixed.json --output fixed_output
python -B bootwave.py examples/before.json --check fixed_output
```

The logger still needs storage. Removing a dependency from the splash screen has not made the missing disk available.

## Count the changes that a normal run misses

```powershell
python -B sweep.py
```

The sweep holds three dependencies fixed. The splash needs Screen, and the logger needs serial and storage. Three further driver dependencies are optional. The applications can depend on each other in either direction, or neither, but never both. That gives eight driver combinations times three application arrangements, or 24 configurations.

There are 52 valid ways to add one optional dependency across those configurations. For each change, the sweep compares five single and ten paired failures. A second calculation follows prerequisites directly, without reading the emitted XML or using the replay engine. It checks that both approaches agree on display availability.

| Observation in this fixture | Count |
| --- | ---: |
| Single-dependency additions | 52 |
| Additions with new display failures | 24 |
| Additions that left both normal times unchanged | 28 |
| Among those 28, additions with new display failures | 8 |
| Paired comparisons of the two versions under the same fault | 780 |

## Find the case outside the replay

Run `python -B impact.py examples/before.json examples/after.json`. You should see four lost cases for the splash app and zero for each other service. Why did the replay show only three?

The storage path must be absent. Screen and the splash path must be present, or the original would also fail. The two remaining signals, serial and logger, can each be present or absent. This gives four combinations. When both are absent, three signals are missing in total. Guard replayed only single and double losses. The structural count also covers that fourth case.

## Use the result in a build

Keep a reviewed baseline and compare it with the candidate under the same timing assumptions. Preserve the HTML and JSON reports with the build results. Treat exit 1 as a reason to inspect a dependency and exit 2 as a failed check. A passing comparison covers only the injected faults. It cannot establish that the target image boots or that a visible frame meets its deadline.
