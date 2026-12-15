# Design — N-Channel JFET Transfer & Self-Bias Analyzer

## Problem Statement
นักศึกษาวิศวกรรมไฟฟ้าที่วิเคราะห์วงจร N-channel JFET แบบ DC มักผิดพลาดเรื่องเครื่องหมายของ `VP`, หน่วย, การเลือกรากนอกช่วงฟิสิกส์ และการไม่ตรวจเงื่อนไขโมเดล จึงต้องการเครื่องมือ CLI สำหรับคำนวณ Transfer Characteristic และจุดทำงาน Self-Bias (Shockley) โดยแสดงผลพร้อมหน่วยและแจ้ง `ERROR/WARNING` อย่างชัดเจนเพื่อตรวจสอบย้อนกลับกับการคำนวณด้วยมือได้

## Scope
- N-channel JFET 1 ตัว, วิเคราะห์ DC เท่านั้น
- Transfer Curve (`ID-VGS`) และ Self-Bias Q-point
- โมเดล Shockley + สมการ DC self-bias
- อินเทอร์เฟซ: Python CLI + หน้าต่างกราฟ (ไม่บันทึกไฟล์อัตโนมัติ)

## Functional Requirements (FR)
- **FR-01 (Input/Unit Parsing):** รับค่า+หน่วยในอินพุตเดียว (`8mA`, `0.008A`, `-4V`, `2kOhm`, `2000ohm`) สำหรับ `IDSS, VP, VGS_min, VGS_max, step, VDD, RD, RS` ตรวจรูปแบบ/หน่วยที่รองรับ และแปลงเป็น SI ก่อนคำนวณ
- **FR-02 (Transfer Curve):** รับ `IDSS, VP, VGS_min, VGS_max, step` สร้างจุดสแกนเอง แล้วคำนวณ `ID = IDSS*(1-VGS/VP)^2` แสดงตาราง CLI และพล็อตกราฟ `ID(mA)` vs `VGS(V)`
- **FR-03 (Self-Bias Q-point):** รับ `VDD, RD, RS, IDSS, VP` คำนวณ `IDQ, VGSQ, VDSQ` จาก `VGS=-ID*RS` ร่วมกับ Shockley โดยเลือกเฉพาะคำตอบที่อยู่ในช่วงฟิสิกส์
- **FR-04 (Validation/Warning):** ตรวจอินพุตและเงื่อนไขโมเดล (`VP<0`, `IDSS>0`, `RD>0`, `RS>0`, `VDD>0`, `step>0`, ช่วง VGS อยู่ใน `VP..0`, `VDS>=VGS-VP`) แล้วรายงานสถานะอย่างโปร่งใส

## Non-functional Requirements (NFR)
- **NFR-01 (Unit Consistency):** แสดงหน่วยชัดเจนทุกผลลัพธ์/กราฟ และแปลงหน่วยก่อนคำนวณเพื่อกันผิดพลาดจากหน่วย
- **NFR-02 (Clear & Verifiable Messages):** แยก `ERROR` กับ `WARNING/Model not applicable` ชัดเจน พร้อมสาเหตุ เพื่อให้ตรวจย้อนกลับด้วยมือได้

## Acceptance Criteria (AC)
- **AC-01 (J1 Transfer):** `IDSS=8mA, VP=-4V, VGS=0V` → ได้ `ID=8mA`
- **AC-02 (J2 Transfer):** `IDSS=8mA, VP=-4V, VGS=VP(-4V)` → ได้ `ID≈0mA` (cutoff)
- **AC-03 (J3 Transfer):** `IDSS=8mA, VP=-4V, VGS=-2V` → ได้ `ID=2mA` ตาม Shockley
- **AC-04 (J4 Self-Bias valid):** `VDD=15V, RD=2kOhm, RS=1kOhm, IDSS=8mA, VP=-4V` → ได้ `IDQ=2mA, VGSQ=-2V, VDSQ=9V` และผ่าน `VDS>=VGS-VP`
- **AC-05 (J5 Warning):** กรณีเดียวกับ AC-04 แต่ `VDD=6V` → ต้องแสดง `WARNING/Model not applicable` เพราะไม่ผ่านเงื่อนไข saturation
- **AC-06 (Invalid input):** หาก `VP>=0`, หน่วยไม่รองรับ, หรือช่วง VGS มีค่านอก `VP<=VGS<=0` → แสดง `ERROR` และไม่คำนวณต่อ

## Out-of-Scope
- ไม่ทำ AC small-signal, MOSFET/BJT อื่น, SPICE, Web app, GUI ซับซ้อน
- ไม่ครอบคลุมกรณีนอกโมเดล Shockley DC ที่กำหนด (เช่น `VGS>0`)
- เหตุผล: โฟกัสความถูกต้องของ DC model และทำให้เสร็จในเวลา 3 ชั่วโมง

## Input / Output Contract
### Input
| พารามิเตอร์ | ตัวอย่าง | หน่วยที่รองรับ | เงื่อนไขหลัก |
|---|---|---|---|
| `IDSS` | `8mA`, `0.008A` | `A`, `mA` | `IDSS > 0` |
| `VP` | `-4V` | `V` | `VP < 0` (N-channel) |
| `VGS_min/max/step` | `-4V`, `0V`, `0.5V` | `V` | `step>0`, min<=max, ทุกจุดอยู่ใน `VP<=VGS<=0` มิฉะนั้น `ERROR` |
| `VDD` | `15V` | `V` | `VDD > 0` |
| `RD, RS` | `2kOhm`, `1000ohm` | `ohm`, `kOhm` | `RD>0`, `RS>0` |

รูปแบบอินพุต: ต้องพิมพ์ “ค่า+หน่วย” ในข้อความเดียว (ไม่รับค่าที่ไม่มีหน่วย/หน่วยไม่รองรับ)

### Output
- **CLI:** ตาราง Transfer (`VGS(V), ID(mA)`) และสรุป Q-point (`IDQ, VGSQ, VDSQ`) + สถานะ
- **Plot:** หน้าต่างกราฟ `ID(mA)` vs `VGS(V)` (ไม่เซฟไฟล์อัตโนมัติ)
- **ERROR:** อินพุต/หน่วย/ช่วง VGS ผิด -> หยุดส่วนนั้น
- **WARNING / Model not applicable:** ไม่พบรากในช่วงฟิสิกส์ หรือ `VDS < VGS-VP` -> ไม่รายงานเป็นผลสำเร็จปกติ

## Architecture / Data Flow

```mermaid
flowchart TD
    A["User Input (CLI)<br/>IDSS, VP, VGS_min/max/step<br/>VDD, RD, RS (ค่า+หน่วย)"] --> B["Parse & Validate<br/>แยกค่า+หน่วย -> SI<br/>ตรวจหน่วย/ช่วงค่า<br/>ตรวจ VGS อยู่ใน VP..0"]
    B -->|ERROR| X["ERROR message<br/>หยุดการคำนวณส่วนนั้น"]
    B -->|Valid| C{"เลือกโหมด"}
    C -->|Transfer| D["Transfer Model<br/>ID = IDSS*(1-VGS/VP)^2<br/>วนคำนวณตามช่วง VGS"]
    C -->|Self-Bias| E["Self-Bias Solver<br/>VGS = -ID*RS + Shockley<br/>เลือกรากในช่วง VP <= VGS <= 0"]
    D --> F["CLI Table<br/>VGS (V), ID (mA)"]
    F --> G["Plot Window<br/>ID(mA) vs VGS(V)"]
    E --> H["Region/Model Check<br/>VDS = VDD-ID*(RD+RS)<br/>VDS >= VGS-VP ?"]
    H -->|Pass| I["CLI Result<br/>IDQ, VGSQ, VDSQ + Valid"]
    H -->|Fail / no valid root| J["WARNING / Model not applicable<br/>+ สาเหตุ"]
    G --> K["Student Verify<br/>เทียบสมการ/เคส J1-J6"]
    I --> K
    J --> K
```

### Module Responsibilities
| โมดูล/ฟังก์ชัน | Input | หน้าที่ | Output |
|---|---|---|---|
| `parse_value_with_unit()` | ข้อความค่า+หน่วย | แยกค่า/หน่วย ตรวจหน่วย แปลงเป็น SI | ค่า SI หรือ `ValueError` |
| `validate_*()` | ค่า SI | ตรวจเงื่อนไขอินพุต/ช่วงโมเดล | ผ่าน หรือ `ValueError` |
| `shockley_id()` / `calc_transfer_curve()` | `IDSS,VP,VGS` | คำนวณ Transfer ด้วย Shockley | จุด `(VGS, ID)` |
| `solve_self_bias()` | `VDD,RD,RS,IDSS,VP` | หาราก Q-point ที่สอดคล้อง self-bias และช่วงฟิสิกส์ | `IDQ,VGSQ` หรือ warning |
| `check_operating_region()` | `IDQ,VGSQ,...` | คำนวณ `VDS` และตรวจ saturation | `VDSQ` + สถานะ |
| `main.py` | CLI args/input | รับอินพุต แสดงตาราง/กราฟ/สถานะ | CLI + plot window |

## Design Decision (Student)
Design reviewed and approved by me: (student to fill name/id)  
Reason: เลือก CLI แบบแยกโมดูล (parse/validate, transfer, self-bias, region check) เพื่อทดสอบทีละส่วน ตรวจหน่วย/สมการได้ง่าย และแยก `ERROR/WARNING` ตามเงื่อนไขโมเดล DC ของ N-channel JFET ให้ชัดเจนภายในเวลาแลบ
