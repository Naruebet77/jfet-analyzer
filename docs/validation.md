# Validation Report — JFET Analyzer

## Test environment
- Python: `py -3` (Python 3.14.2)
- Command style: `py src/main.py ...`
- Notes: matplotlib installed (`3.11.2`) for plot mode. CLI checks below were run with `--no-plot` for Transfer where noted.

## Manual reference calculations (required)

### 1) Transfer case (J3) — Shockley equation
Given: `IDSS = 8 mA`, `VP = -4 V`, `VGS = -2 V` (N-channel, valid range `VP <= VGS <= 0`)

Shockley:
`ID = IDSS * (1 - VGS/VP)^2`

Substitution:
- `VGS/VP = (-2) / (-4) = 0.5`
- `1 - VGS/VP = 1 - 0.5 = 0.5`
- `(0.5)^2 = 0.25`
- `ID = 8 mA * 0.25 = 2 mA`

Expected: `ID = 2 mA`

### 2) Self-bias case (J4) — equation solving + physical root selection
Given: `VDD=15 V, RD=2 kOhm, RS=1 kOhm, IDSS=8 mA, VP=-4 V`, `VG≈0`, `IG≈0`

Self-bias relation:
- `VGS = VG - VS = -ID * RS`
- With `RS=1 kOhm`, `ID(mA) = -VGS(V) / 1kOhm = -VGS` (in mA when VGS is in volts)

Shockley:
- `ID = IDSS * (1 - VGS/VP)^2 = 8 * (1 - VGS/(-4))^2 = 8 * (1 + VGS/4)^2` (mA)

Equate:
- `-VGS = 8 * (1 + VGS/4)^2`
- `-VGS = 8 * (1 + VGS/2 + VGS^2/16)`
- `-VGS = 8 + 4*VGS + (VGS^2)/2`
- Multiply by 2: `-2*VGS = 16 + 8*VGS + VGS^2`
- `VGS^2 + 10*VGS + 16 = 0`
- `(VGS + 2)(VGS + 8) = 0`

Roots: `VGS = -2 V` or `VGS = -8 V`

Physical root selection:
- Valid N-channel model range is `VP <= VGS <= 0` => `-4 <= VGS <= 0`
- `VGS = -2 V` is valid
- `VGS = -8 V` is rejected (outside physical/model range)

Then:
- `IDQ = -VGSQ/RS = -(-2)/1k = 2 mA`
- `VDSQ = VDD - IDQ*(RD+RS) = 15 - 2mA*(2k+1k) = 15 - 6 = 9 V`
- Saturation check: `VDSQ >= VGSQ - VP ? 9 >= (-2 - (-4)) => 9 >= 2` PASS

Expected: `IDQ=2mA, VGSQ=-2V, VDSQ=9V`, saturation condition passes.

## Test cases (observed from actual CLI runs)

| Case | Input / Condition | Expected | Observed (program) | PASS/FAIL |
|---|---|---|---|---|
| J1 (Transfer) | `IDSS=8mA, VP=-4V, VGS=0V` (from `demo`) | `ID = IDSS = 8mA` | `ID = 8 mA` | PASS |
| J3 (Transfer) | `IDSS=8mA, VP=-4V, VGS=-2V` (from `demo` / transfer table) | `ID = 2mA` by Shockley | `ID = 2 mA` | PASS |
| J4 (Self-Bias valid) | `VDD=15V, RD=2kOhm, RS=1kOhm, IDSS=8mA, VP=-4V` | `IDQ=2mA, VGSQ=-2V, VDSQ=9V`, saturation passes | `Status=Valid`, `IDQ=2 mA`, `VGSQ=-2 V`, `VDSQ=9 V`, `VDS >= VGS-VP ? 9 V >= 2 V` | PASS |
| J5 (Self-Bias warning) | same as J4 but `VDD=6V` | Model/saturation warning (not false success), because `VDS=0V < 2V` | `Status=WARNING / Model not applicable`, computed `IDQ=2 mA, VGSQ=-2 V, VDSQ=0 V`, warning reason shown | PASS |
| J6 (Invalid input) | `VP=+4V` (invalid for N-channel) on transfer command | `ERROR` and stop (no calculation result) | `ERROR: VP must be < 0 for an N-channel JFET (example: -4V)` (exit code 2) | PASS |

## Extra checks (also observed)
- J2 (`VGS=VP=-4V`) from `demo`: `ID = 0 mA` (PASS, cutoff boundary)
- Transfer sweep with out-of-model point (`VGS_max=1V`, VP=-4V): `ERROR: VGS sweep contains value outside model range (VP <= VGS <= 0)...` (PASS, strict policy)

## Commands used (actual)
```powershell
py src/main.py demo
py src/main.py transfer --idss 8mA --vp -4V --vgs-min -4V --vgs-max 0V --step 1V --no-plot
py src/main.py self-bias --idss 8mA --vp -4V --vdd 15V --rd 2kOhm --rs 1kOhm
py src/main.py self-bias --idss 8mA --vp -4V --vdd 6V --rd 2kOhm --rs 1kOhm
py src/main.py transfer --idss 8mA --vp 4V --vgs-min -4V --vgs-max 0V --step 1V --no-plot
```

## Conclusion
- Transfer calculations match Shockley manual results for tested cases.
- Self-bias solver returns the physically valid root (`-2V`, not `-8V`) and checks saturation.
- Invalid input and out-of-model conditions are reported as `ERROR`/`WARNING` (not false success).