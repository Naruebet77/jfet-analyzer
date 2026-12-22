# jfet-analyzer → FET Bias & Q-Point Analyzer (Lab 06)

โปรเจกต์เดี่ยววิชา ENG29 2121 ต่อยอดจาก **Lab 05 (N-channel JFET DC Analyzer)** เป็น **Lab 06: FET Bias & Q-Point Analyzer**
ครอบคลุม FET 3 ตระกูลและวงจรไบอัส 4 แบบ รวม **9 กรณี EE01–EE09** พร้อมกราฟวิศวกรรมและ Web UI ที่ออกแบบเอง

- **Repository URL:** https://github.com/Naruebet77/jfet-analyzer

## สิ่งที่ระบบทำได้

- **Device ครบ 3 ตระกูล:** JFET, d-MOSFET (Shockley `ID = IDSS(1 − VGS/VP)²`) และ e-MOSFET (Square-law `ID = K(VGS − VT)²`)
- **Bias ครบ 4 แบบ:** Fixed, Self, Voltage-Divider, Drain-to-Gate Feedback
- **Q-point จากสมการจริง:** แก้จุดตัด Device Transfer = Circuit Bias Relation แบบสมการกำลังสอง เลือก Physical Root ตรวจ Node Voltages (`VG, VS, VD, VGS, VDS`) และ Operating Region
- **Engineering Status ตาม ER-02:** `MODEL_VALID`, `CUTOFF`, `WARNING / MODEL NOT APPLICABLE`, `ERROR` — หาก Region ไม่ผ่านจะไม่แสดงตัวเลขเป็น Q-point
- **กราฟ 2 ระบบพิกัด (ER-04):** Transfer Curve × Bias Line บน `VGS–ID` และ DC Drain Load Line บน `VDS–ID`
- **Schematic SVG ต่อวงจร:** แยกสัญลักษณ์ JFET / d-MOSFET / e-MOSFET และตำแหน่ง `RG, RD, RS, R1, R2` ให้สอดคล้องกับสมการ
- **Web UI โต้ตอบได้ (ER-01/ER-05):** เลือกเคส EE01–EE09 หรือ Device+Bias, ปรับพารามิเตอร์/สไลเดอร์ แล้ว Q, กราฟ, สถานะอัปเดตจาก Input ปัจจุบันทันที
- **คง CLI Lab 05 ไว้ครบ** (`transfer`, `self-bias`, `demo`) และเพิ่ม `analyze`, `validate-lab6`

## Requirements

- Python 3.10+ (พัฒนาและทดสอบด้วย Python 3.14.2)
- `matplotlib>=3.8`, `Flask>=3.0`

## Setup (Windows / PowerShell)

```powershell
cd "C:\Users\b6821227\Documents\GitHub\jfet-analyzer"
py -m pip install -r requirements.txt
```

## Run — Web UI (Lab 06)

```powershell
py src/web_app.py
```
เปิด `http://127.0.0.1:5001` เลือกปุ่ม `EE01`–`EE09` หรือเลือก Device + Bias แล้วปรับพารามิเตอร์/สไลเดอร์

## Run — CLI Lab 06

```powershell
py src/main.py validate-lab6
py src/main.py analyze --case EE02
py src/main.py analyze --case EE02 --vdd 6V
py src/main.py analyze --case EE07 --vg 1V
py src/main.py analyze --case EE09 --rg 500kOhm
```

ตัวอย่างคำสั่ง override: `--vdd 15V --rd 2kOhm --rs 1kOhm --idss 8mA --vp -4V --vt 2V --k 0.5mA/V2 --vg 4V --r1 200kOhm --r2 100kOhm --rg 100kOhm`

## Run — CLI Lab 05 (คงเดิม)

```powershell
py src/main.py demo
py src/main.py transfer --idss 8mA --vp -4V --vgs-min -4V --vgs-max 0V --step 1V --no-plot
py src/main.py self-bias --idss 8mA --vp -4V --vdd 15V --rd 2kOhm --rs 1kOhm
```

## Coverage (EE01–EE09)

| Case | Device | Bias | ค่าอ้างอิงหลัก |
|---|---|---|---|
| EE01 | JFET | Fixed Bias | `VGG=−2V` (เลือกเอง) |
| EE02 | JFET | Self-Bias | `VDD=15, RD=2, RS=1, IDSS=8, VP=−4` |
| EE03 | JFET | Voltage-Divider | `RD=1, RS=1, R1=400, R2=100` |
| EE04 | d-MOSFET | Fixed Bias | `RD=0.5, RS=0, VG=+1` |
| EE05 | d-MOSFET | Self-Bias | `RD=0.5, RS=0.2` (เลือกเอง) |
| EE06 | d-MOSFET | Voltage-Divider | `RD=0.5, RS=0.2, R1=400, R2=100` |
| EE07 | e-MOSFET | Fixed Bias | `RD=2, RS=0, VT=2, K=1, VG=+4` |
| EE08 | e-MOSFET | Voltage-Divider | `RD=2, RS=0.5, VT=2, K=0.5, R1=200, R2=100` |
| EE09 | e-MOSFET | Drain Feedback | `VDD=12, RD=2, RS=0, VT=2, K=1, RG` |

หน่วยทั้งหมด: **V, kΩ, mA**, และ `K` ใน **mA/V²** (พิมพ์ `1mA/V2` หรือ `1mA/V^2`)

## Input Format

รับค่าแบบ `ค่า+หน่วย` ในข้อความเดียวกัน (ไม่รับเลขเปล่า):
- กระแส: `8mA`, `0.008A`
- แรงดัน: `-4V`, `15V`
- ความต้านทาน: `2kOhm`, `2000ohm`
- K: `1mA/V2`, `0.5mA/V^2`, `0.001A/V2`

กติกา: `VP < 0`, `VT > 0`, `VDD > 0`; อินพุตผิด → `ERROR`; อินพุตถูกแต่แบบจำลองไม่ครอบคลุม → `WARNING` หรือ `CUTOFF`

## Project Structure

```
jfet-analyzer/
├── README.md
├── requirements.txt
├── docs/
│   ├── ideas.md, design.md, step0-setup.md   (Lab 05)
│   └── validation.md                        (Lab 05 + Lab 06 evidence)
├── src/
│   ├── main.py            # CLI Lab 05 + Lab 06
│   ├── jfet_model.py      # unit parser + Shockley (Lab 05 base)
│   ├── self_bias.py       # Lab 05 self-bias solver
│   ├── fet_devices.py     # 3 FET device models + region check
│   ├── bias_circuits.py   # 4 bias relations + EE01–EE09 catalog
│   ├── qpoint.py          # unified Q-point solver (Physical Root + status)
│   ├── plotting.py        # Transfer×Bias & Drain Load Line PNG
│   ├── schematic.py       # inline SVG schematics
│   ├── web_app.py         # Flask Web UI (Lab 06)
│   └── templates/index.html
└── tests/
    └── test_lab06.py      # 12 automated tests
```

## Validation

```powershell
py -m unittest discover -s tests -v
py src/main.py validate-lab6
```

รายละเอียดการคำนวณด้วยมือ 3 ตระกูล ตารางครบ 9 เคส Sensitivity และกรณี Warning/Cutoff อยู่ใน [`docs/validation.md`](docs/validation.md)
