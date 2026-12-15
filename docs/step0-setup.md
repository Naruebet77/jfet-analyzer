# Step 0 Setup Check (jfet-analyzer)

## ผลตรวจสภาพแวดล้อม (เครื่องนี้)
- โฟลเดอร์โปรเจกต์: `C:\Users\b6821227\Documents\GitHub\jfet-analyzer`
- Git repo: มีอยู่แล้ว (`.git` พบ) และมี commit เริ่มต้น `f666bbe Initial commit`
- Branch ปัจจุบัน: `main`
- Python launcher: ใช้งานได้ (`py --version` => Python 3.14.2)
- คำสั่ง `python`: ไม่ใช่ interpreter จริงในเครื่องนี้ (เป็น Microsoft Store alias) ให้ใช้ `py` แทน
- Git command (`git`): ไม่ได้อยู่ใน PATH ตอนนี้ แต่มี bundled git ของ GitHub Desktop:
  - `C:\Users\b6821227\AppData\Local\GitHubDesktop\app-4.0.0\resources\app\git\cmd\git.exe`
- matplotlib (ผ่าน `py`): ยังไม่ติดตั้ง

## สิ่งที่จัดให้แล้วใน Step 0
- ตรวจสอบ repo/branch/เครื่องมือพื้นฐาน
- สร้างโฟลเดอร์โครงงานเริ่มต้น:
  - `docs/`
  - `src/`
  - `outputs/`
- เพิ่มไฟล์ตั้งต้น:
  - `README.md`
  - `.gitignore`
  - `docs/step0-setup.md`

## คำสั่งที่ใช้ตรวจ/ใช้งานได้ (แนะนำบนเครื่องนี้)
```powershell
# Python
py --version
py -c "import matplotlib; print(matplotlib.__version__)"

# ติดตั้ง matplotlib ถ้ายังไม่มี
py -m pip install matplotlib

# Git (ถ้า git ไม่อยู่ใน PATH ให้ใช้ bundled git ของ GitHub Desktop)
& "$env:LOCALAPPDATA\GitHubDesktop\app-4.0.0\resources\app\git\cmd\git.exe" -C "C:\Users\b6821227\Documents\GitHub\jfet-analyzer" status
```

## หมายเหตุตาม Lab Step 0
- Repo นี้แยกจาก BJT เดิมแล้ว (เป็น repo ใหม่ชื่อ `jfet-analyzer`)
- ขั้นตอนถัดไป (Step 1) ต้องเป็นการคิด/กำหนดโจทย์ของนักศึกษาเองก่อนใช้ AI
