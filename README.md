# jfet-analyzer

โปรเจกต์เดี่ยว (Lab 05) สำหรับวิเคราะห์ **N-channel JFET (DC)** แบบใช้โมเดล Shockley  
ครอบคลุม:
- Transfer Characteristic (`ID` vs `VGS`)
- Self-Bias Q-point (`IDQ`, `VGSQ`, `VDSQ`)
- ตรวจเงื่อนไขโมเดล/ช่วงฟิสิกส์ และแสดง `ERROR` / `WARNING` อย่างชัดเจน

> Scope ตามแลบ: DC เท่านั้น (ไม่ทำ AC small-signal, MOSFET, SPICE, Web/GUI ซับซ้อน)

## Requirements
- Python 3.10+ (ทดสอบบนเครื่องนี้ด้วย Python 3.14.2 ผ่านคำสั่ง `py`)
- `matplotlib` (สำหรับพล็อตกราฟ Transfer)

## Setup (Windows / PowerShell)
```powershell
cd "C:\Users\b6821227\Documents\GitHub\jfet-analyzer"
py -m pip install -r requirements.txt
```

ตรวจสอบเร็ว:
```powershell
py --version
py -c "import matplotlib; print(matplotlib.__version__)"
```

## Run Commands

### 1) Demo (แสดงเคส J1-J5 แบบข้อความ)
```powershell
py src/main.py demo
```

### 2) Transfer Characteristic (CLI table + plot window)
```powershell
py src/main.py transfer --idss 8mA --vp -4V --vgs-min -4V --vgs-max 0V --step 1V
```

โหมดไม่เปิดกราฟ (ใช้ตรวจตารางเร็ว ๆ):
```powershell
py src/main.py transfer --idss 8mA --vp -4V --vgs-min -4V --vgs-max 0V --step 1V --no-plot
```

### 3) Self-Bias Q-point
กรณีผ่านเงื่อนไข saturation (J4):
```powershell
py src/main.py self-bias --idss 8mA --vp -4V --vdd 15V --rd 2kOhm --rs 1kOhm
```

กรณีเตือนโมเดลไม่ครอบคลุม (J5, VDS ต่ำเกิน):
```powershell
py src/main.py self-bias --idss 8mA --vp -4V --vdd 6V --rd 2kOhm --rs 1kOhm
```

## Input Format (สำคัญ)
โปรแกรมรับค่าแบบ **ค่า+หน่วยในข้อความเดียว** (ไม่รับเลขลอยไม่มีหน่วย)

ตัวอย่างที่รองรับ:
- กระแส: `8mA`, `0.008A`
- แรงดัน: `-4V`, `15V`
- ความต้านทาน: `2kOhm`, `2000ohm`

กติกาหลัก:
- `VP < 0` สำหรับ N-channel JFET
- ช่วงสแกน Transfer ต้องอยู่ในโมเดล `VP <= VGS <= 0` (ถ้ามีค่านอกช่วงจะ `ERROR`)
- อินพุตผิด/หน่วยไม่รองรับ -> `ERROR`
- อินพุตถูกต้องแต่โมเดลไม่ครอบคลุม (เช่นไม่ผ่าน saturation) -> `WARNING / Model not applicable`

## Example Output (ย่อ)

### Transfer (`--no-plot`)
```text
Transfer Characteristic (N-channel JFET, Shockley model)
     VGS (V)      ID (mA)
--------------------------
          -4            0
          -3          0.5
          -2            2
          -1          4.5
           0            8
```

### Self-Bias (J4)
```text
Self-Bias Result:
  Status = Valid
  IDQ    = 2 mA
  VGSQ   = -2 V
  VDSQ   = 9 V
  Check  = VDS >= VGS - VP ? 9 V >= 2 V
```

## Project Structure
```text
jfet-analyzer/
├── README.md
├── requirements.txt
├── docs/
│   ├── ideas.md
│   ├── design.md
│   ├── validation.md
│   └── step0-setup.md
└── src/
    ├── main.py
    ├── jfet_model.py
    └── self_bias.py
```

## Notes / Validation
- รายละเอียดการตรวจสอบและการคำนวณอ้างอิงด้วยมืออยู่ใน `docs/validation.md`
- กรณี J5 ถูกออกแบบให้แสดง warning (ไม่ใช่ success ปลอม) เมื่อ `VDS < VGS - VP`