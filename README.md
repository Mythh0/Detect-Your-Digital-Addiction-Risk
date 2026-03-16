# 📱 DigitDetox v2 — With Real Phone Connection

## 📁 All Files

```
digital-addiction-v2/
├── backend/
│   ├── app.py               ← Flask API (UPDATED - new phone endpoints)
│   ├── model.py             ← ML Model (same)
│   ├── android_bridge.py    ← NEW - reads real phone data via ADB
│   ├── requirements.txt     ← Python libraries
│   └── addiction_model.pkl  ← Auto-generated on first run
└── frontend/
    └── index.html           ← Dashboard (UPDATED - live phone data UI)
```

---

## 🚀 How to Run

### Without Phone (Manual mode)
```bash
cd backend
pip install -r requirements.txt
python app.py
# open frontend/index.html in browser
```

### With Real Phone (Live mode)
```bash
# Terminal 1 - Backend
cd backend
pip install -r requirements.txt
python app.py

# Terminal 2 - Phone bridge
cd backend
python android_bridge.py

# Then open frontend/index.html in browser
```

---

## 🆕 What's New in v2

| Feature | v1 | v2 |
|---|---|---|
| Manual input | ✅ | ✅ |
| Real phone data | ❌ | ✅ |
| Auto form fill | ❌ | ✅ |
| History tab | ❌ | ✅ |
| Phone status badge | ❌ | ✅ |
| Live data banner | ❌ | ✅ |
| Demo mode (no phone) | ❌ | ✅ |
| Setup guide tab | ❌ | ✅ |
