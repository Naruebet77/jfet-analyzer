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

## Conclusion (Lab 05)
- Transfer calculations match Shockley manual results for tested cases.
- Self-bias solver returns the physically valid root (`-2V`, not `-8V`) and checks saturation.
- Invalid input and out-of-model conditions are reported as `ERROR`/`WARNING` (not false success).

---

# Lab 06 Validation — FET Bias & Q-Point Analyzer

## Scope & engine
- Unified solver: `src/qpoint.py` → `solve_qpoint(case_id, overrides)`, ใช้ทั้ง CLI (`analyze`) และ Web UI (`web_app.py`)
- ทดสอบอัตโนมัติ: `py -m unittest discover -s tests -v` (12 tests ผ่าน)
- ตรวจครบ 9 เคส: `py src/main.py validate-lab6`

## Equation consistency — ตัวอย่างตรวจด้วยมือ 3 ตระกูล

### 1) JFET · EE02 Self-Bias (`VDD=15V, RD=2kΩ, RS=1kΩ, IDSS=8mA, VP=−4V`)
- Bias: `VGS = −ID·RS = −ID` (เมื่อ ID เป็น mA)
- Shockley: `ID = 8(1 − VGS/(−4))² = 8(1 + VGS/4)²`
- แทนได้ `VGS² + 10VGS + 16 = 0` → ราก `VGS = −2 V` หรือ `−8 V`
- คัดราก: `−8 V < VP = −4 V` ใช้ไม่ได้ → **VGSQ = −2 V, IDQ = 2 mA**
- `VDSQ = 15 − 2(2+1) = 9 V`; ตรวจ `VDS ≥ VGS−VP` → `9 ≥ 2` PASS

### 2) d-MOSFET · EE04 Fixed Bias (`VDD=15V, RD=0.5kΩ, RS=0, VG=+1V, IDSS=8mA, VP=−4V`)
- `VGS = VG = +1 V` (อนุญาตเพราะ d-MOSFET มีฉนวน Gate ไม่ใช่ PN reverse-biased)
- `ID = 8(1 − 1/(−4))² = 8(1.25)² = 12.5 mA`
- `VDSQ = 15 − 12.5(0.5) = 8.75 V`; ตรวจ `VDS ≥ VGS−VP = 1+4 = 5 V` → `8.75 ≥ 5` PASS

### 3) e-MOSFET · EE09 Drain-to-Gate Feedback (`VDD=12V, RD=2kΩ, RS=0, VT=2V, K=1mA/V², IG≈0`)
- `VG ≈ VD = 12 − 2·ID(mA)` → `VGS = 12 − 2·ID`
- Square-law: `ID = (VGS − 2)²` → แทน `VGS = 12 − 2ID` ได้ `4ID² − 41ID + 100 = 0`
- ราก `ID = 4 mA` หรือ `6.25 mA`; `ID=6.25` ให้ `VGS = −0.5 V < VT` → ตัดออก
- **IDQ = 4 mA, VGSQ = 4 V, VDSQ = 4 V**; ตรวจ `VDS ≥ VGS−VT = 2 V` → PASS

## Coverage — ผลจริงจาก `py src/main.py validate-lab6`

| Case | Device / Bias | IDQ | VGSQ | VDSQ | Status |
|---|---|---:|---:|---:|---|
| EE01 | JFET Fixed | 2 mA | −2 V | 11 V | MODEL_VALID |
| EE02 | JFET Self | 2 mA | −2 V | 9 V | MODEL_VALID |
| EE03 | JFET Divider | 4.12702 mA | −1.12702 V | 6.74597 V | MODEL_VALID |
| EE04 | d-MOSFET Fixed | 12.5 mA | 1 V | 8.75 V | MODEL_VALID |
| EE05 | d-MOSFET Self | 4.68871 mA | −0.937742 V | 11.7179 V | MODEL_VALID |
| EE06 | d-MOSFET Divider | 11.266 mA | 0.746794 V | 7.11378 V | MODEL_VALID |
| EE07 | e-MOSFET Fixed | 4 mA | 4 V | 7 V | MODEL_VALID |
| EE08 | e-MOSFET Divider | 2 mA | 4 V | 10 V | MODEL_VALID |
| EE09 | e-MOSFET Feedback | 4 mA | 4 V | 4 V | MODEL_VALID |

EE01 (`VGG=−2V`) และ EE05 (`RS=0.2kΩ`) เป็นชุดค่าที่นักศึกษาเลือกเอง โดยเลือกให้ `VGS` อยู่ในช่วงแบบจำลองและผ่าน saturation

## Sensitivity (ทดสอบการเปลี่ยนพารามิเตอร์แล้ว Q/กราฟเปลี่ยน)

| การเปลี่ยน | ผลที่สังเกตได้ | เหตุผลทางวงจร |
|---|---|---|
| EE02 เพิ่ม `RS` (1 → 1.5 kΩ) | ความชัน `|ΔID/ΔVGS| = 1/RS` ลดลง (เส้น Bias แบนลง), `IDQ` ลดลง, `VGSQ` เป็นลบมากขึ้น | `VGS = −ID·RS` |
| EE07 ลด `VG` (4 → 1 V) | เปลี่ยนจาก `IDQ=4 mA` เป็น **CUTOFF** (`ID=0, VDS=15 V`) | `VG ≤ VT = 2 V` |
| EE09 เปลี่ยน `RG` (10 → 500 kΩ) | `IDQ, VGSQ, VDSQ` ไม่เปลี่ยน | `IG ≈ 0` → ไม่มี voltage drop บน `RG` |

## Model limits / Warning (ต้องไม่ยืนยัน Q-point)

| คำสั่ง | ผล | เหตุผล |
|---|---|---|
| `py src/main.py analyze --case EE02 --vdd 6V` | `WARNING / MODEL NOT APPLICABLE` | `VDS = 0 V < VGS−VP = 2 V` ไม่ผ่าน saturation จึงไม่แสดงตัวเลขเป็น Q |
| `py src/main.py analyze --case EE07 --vg 1V` | `CUTOFF` | `VGS = 1 V ≤ VT = 2 V` |
| `py src/main.py analyze --case EE01 --vg 1V` | `WARNING / MODEL NOT APPLICABLE` | JFET Gate ถูก forward-bias (`VGS > 0`) ใช้ Shockley ไม่ได้ |
| `py src/main.py analyze --case EE02 --vp 4V` | `ERROR` (exit 2) | `VP` ต้องเป็นลบสำหรับ N-channel |

## Graphical & UI checks
- กราฟ A: `Transfer × Bias Line` บนแกน `VGS–ID` มีจุด Q ตรง `(VGSQ, IDQ)` ที่คำนวณได้
- กราฟ B: `DC Drain Load Line` บนแกน `VDS–ID` มีจุด Q ตรง `(VDSQ, IDQ)`
- Schematic SVG แยกสัญลักษณ์ JFET (ลูกศร Gate เข้าช่อง) กับ MOSFET (ฉนวน Gate, channel ทึบสำหรับ d-MOSFET / ประสำหรับ e-MOSFET) และวาง `RG, RD, RS, R1, R2` ตามวงจรจริง
- เมื่อ Status เป็น WARNING ทั้งสองกราฟจะไม่แสดงจุด Q และแสดงข้อความเตือนแทน
- Web UI: `py src/web_app.py` → `http://127.0.0.1:5001` เลือก EE01–EE09 หรือ Device+Bias ได้ ปรับพารามิเตอร์/สไลเดอร์แล้วผลอัปเดตทันที
- การแก้ไขที่ตรวจสอบเพิ่มเติม:
  - ปุ่ม preset `EE01–EE09` ส่งค่า `preset` ผ่าน hidden input `preset-input` ไม่ถูก `form.submit()` ตัดทิ้ง
  - เมื่อสถานะเป็น `WARNING` หน้าเว็บยังแสดงสมการ Schematic และกราฟพร้อมกล่องเตือน (โดยไม่แสดงการ์ดค่า `IDQ/VGSQ/VDSQ` เป็นคำตอบที่ยืนยันแล้ว)
  - ปรับแกน X ของกราฟ Transfer ให้เห็นจุด `CUTOFF` / เส้น Bias กรณี `WARNING` (เช่น `EE07` ที่ `VG=1V`, `EE01` ที่ `VG=+1V`) และปรับแกน Y ของ `EE09` ไม่ให้ปลายกราฟ Square-law บีบจุด Q ติดแกนล่าง
  - เพิ่มจุด `(VT, 0)` บนเส้น Transfer ของ e-MOSFET และแก้สายต่อ/ตำแหน่งป้าย `RG` ใน Schematic SVG ของ `EE09` รวมถึงปลายลูกศร JFET/MOSFET
  - แก้ข้อความซ้ำ `ERROR: ERROR:` เมื่อกรอกอินพุตผิดรูปแบบ

## คำตอบสรุปการเรียนรู้ (Lab 06)

1. **จุดตัด Transfer Characteristic กับ Bias Line ให้ผลทางวิศวกรรมอะไร?**
   ให้จุดทำงาน DC (`VGSQ, IDQ`) ซึ่งเป็นค่าเดียวที่สอดคล้องพร้อมกันทั้งสมการอุปกรณ์ (Shockley หรือ Square-law) และสมการวงจรไบอัส จากนั้นจึงนำ `IDQ` ไปหาตำแหน่งบน DC Drain Load Line เพื่อได้ `VDSQ`
2. **เหตุใด e-MOSFET ต้องพิจารณา `VT` และวงจร Gate Bias ต่างจาก JFET?**
   e-MOSFET เป็นอุปกรณ์ Normally-off ที่ไม่นำกระแสจนกว่า `VGS > VT` จึงต้องใช้ Gate Bias ที่เป็นบวกสูงกว่า `VT` (เช่น Fixed, Voltage-Divider หรือ Drain-to-Gate Feedback) และไม่ใช้ Self-Bias แบบ Gate ลงกราวด์เหมือน JFET ซึ่งเป็น Normally-on (`VP < 0`, ทำงานที่ `VP ≤ VGS ≤ 0`)
3. **การเปลี่ยน `RS` ส่งผลต่อเส้น Bias และ Q อย่างไร?**
   ใน Self-Bias และ Voltage-Divider (`VGS = VG − ID·RS`) เมื่อเพิ่ม `RS` ความชันของเส้น Bias บนกราฟ `ID–VGS` จะแบนลง/ค่า `ID` ที่แกนตั้งลดลง (ทำให้ `VGS` เปลี่ยนไปทางลบมากขึ้นต่อกระแสเท่าเดิม) จึงได้ `IDQ` ลดลงและ `VGSQ` เป็นลบมากขึ้น (สำหรับ JFET) หรือลดลงใกล้ `VT` (สำหรับ e-MOSFET)
4. **Feedback Bias และ Self-Bias ต่างกันอย่างไรในการกำหนด `VGS`?**
   Self-Bias ใช้ตัวต้านทานที่ขา Source (`RS`) กับ Gate อ้างกราวด์ ทำให้ `VGS = −ID·RS` (ต้องเป็นลบ จึงเหมาะกับ JFET/d-MOSFET) ส่วน Drain-to-Gate Feedback ต่อ Gate เข้ากับ Drain ผ่าน `RG` (`IG ≈ 0`) ทำให้ `VG ≈ VD = VDD − ID·RD` และได้ `VGS = VDD − ID·(RD+RS)` ซึ่งเป็นบวกและเหมาะกับ e-MOSFET
5. **เพราะเหตุใดผล Q จากสมการเดียวอาจไม่ใช่ Q ที่ใช้งานได้จริง?**
   เพราะสมการกำลังสองอาจให้สองรากโดยมีรากหนึ่งอยู่นอกช่วงทางฟิสิกส์ (เช่น `VGS < VP`, `VGS ≤ VT` หรือ `JFET VGS > 0`) หรือแม้รากอยู่ในช่วงอุปกรณ์ก็อาจไม่ผ่านเงื่อนไข Saturation (`VDS ≥ VGS − VP` หรือ `VDS ≥ VGS − VT`) เช่นเมื่อ `VDD` ต่ำเกินไป จึงต้องตรวจทั้ง Physical Root, Node Voltages และ Operating Region ทุกครั้ง
