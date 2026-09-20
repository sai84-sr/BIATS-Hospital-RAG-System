# 🏥 BIATS-II: Bio-Informatic Assistive Triage & Telemetry System

> **Assistive Clinical Communication, Real-Time Telemetry & Vector-RAG Triage Platform**

BIATS-II is an end-to-end clinical communication and vital monitoring system designed for non-verbal, paralyzed, or motor-impaired ICU and inpatient ward patients. By converting micro-gestures or single-switch touch inputs (encoded as Morse pulses) into natural language clinical requests, the platform bridges the gap between bedridden patients and medical staff with millisecond response times and intelligent triage routing.

---

## 🌟 Key Capabilities

### 1. 2-Way Patient Chatbot Terminal (`/patient/<id>`)
- **Conversational Care HUD**: Real-time two-way messaging terminal between the patient, ward nurses, and hospital administration.
- **Continuous Vitals Stream**: Embedded HUD displaying live Heart Rate (BPM), Pulse Oximetry (SpO2 %), Blood Pressure (mmHg), Respiratory Rate, and real-time ECG lead traces.
- **Emergency Action Buttons**: Instant one-touch "Nurse Alert" and "EMERGENCY SOS" triggers.
- **Morse Decoder & Speech Assist**: Simulated micro-switch inputs with instant audio-visual feedback and automated RAG intent decoding.

### 2. Ward Nursing Dispatch Hub (`/ward/<id>`)
- **Active Bedside Roster**: Centralized telemetry dashboard displaying assigned patient names, bed numbers, doctor priority ranks, and triage states.
- **Anomaly Detection Alerts**: Dynamic triggers for tachycardia, desaturation, or hypertensive spikes.
- **Actionable Triage Queue**: Incoming decoded patient requests categorized by severity (`CRITICAL`, `URGENT`, `ROUTINE`) with confidence probability scores and one-click Nurse Acknowledgment/Dispatch.

### 3. Hospital Admin "God-Mode" Control Center (`/admin`)
- **Global Patient Matrix**: Real-time cross-ward telemetry monitoring all patients simultaneously.
- **Granular Alert Routing**: Direct dispatch of administrative announcements and emergency orders with target selection:
  - 🔘 **Ward Dispatch Only**
  - 🔘 **Patient Terminal Only**
  - 🔘 **Dual Broadcast (Both Ward & Patient)**
- **Interactive Alert Lifecycle Log**: Live tracking of issued alerts with real-time status management (`PENDING`, `ACKNOWLEDGED`, `RESOLVED`).

---

## 🧠 Technology Stack & Architecture

```
[ Patient Micro-Touch / Morse Input ]
                 │
                 ▼
[ Flask-SocketIO Core Server (biats_hospital_server.py) ]
    ├── Bio_ClinicalBERT Embedding Engine (Transformers)
    ├── ChromaDB Vector Search (Semantic Retrieval)
    ├── SQLite Enterprise Patient & Conversation DB (biats.db)
    └── Real-time WebSocket Multi-Node Telemetry Broadcaster
                 │
  ┌──────────────┼──────────────┐
  ▼              ▼              ▼
[ Patient HUD ] [ Ward Hub ]  [ Admin God-Mode ]
```

- **Backend**: Python 3.10+, Flask, Flask-SocketIO, Eventlet / Gevent.
- **Clinical AI / RAG**: HuggingFace `emilyalsentzer/Bio_ClinicalBERT` embedding pipeline paired with a local persistent `ChromaDB` vector collection for nearest-neighbor semantic matching.
- **Database**: SQLite3 (`biats.db`) tracking patient rosters, nurse response times, and communication logs.
- **Frontend**: Glassmorphism dark-mode UI with Vanilla HTML5, CSS3, JavaScript, and Chart.js.

---

## 📁 Repository Structure

```
BIATS_System_V1_Stable/
│
├── biats_hospital_server.py      # Core WebSocket server, RAG pipeline & telemetry loops
├── init_db.py                    # Database schema setup & 40-patient cross-ward generator
├── biats.db                      # SQLite hospital database
├── requirements.txt              # Python library dependencies
├── run_simulation.bat            # One-click startup script for Windows
├── 1_million_variations.jsonl    # Synthetic clinical corpus variations & benchmark dataset
│
├── templates/                    # Dynamic Glassmorphism Web Interfaces
│   ├── patient.html              # Patient 2-way terminal & vitals monitor
│   ├── ward.html                 # Ward nursing triage and dispatch console
│   └── admin.html                # Executive command center with alert routing
│
├── clinicalbert_model/           # Local weights & tokenizer for Bio_ClinicalBERT
└── biats_chroma_db/              # Persistent ChromaDB semantic vector embeddings
```

---

## 🚀 Getting Started

### 1. Prerequisites
- Python 3.10 or higher
- Modern Web Browser (Chrome, Edge, Firefox)

### 2. Installation
Install the necessary dependencies:
```bash
pip install -r requirements.txt
```

### 3. Initialize Hospital Database
Initialize the SQLite database with 40 patients distributed across Ward 1 and Ward 2:
```bash
python init_db.py
```

### 4. Launch the System
Run the simulation server using the batch script or Python command:
```bash
# Using the Windows batch script:
run_simulation.bat

# Or directly with Python:
python biats_hospital_server.py --port 5050
```

### 5. Access the Terminals
Open your browser and navigate to:
- **Patient 1 Terminal**: [http://127.0.0.1:5050/patient/1](http://127.0.0.1:5050/patient/1)
- **Ward 1 Dispatch Hub**: [http://127.0.0.1:5050/ward/1](http://127.0.0.1:5050/ward/1)
- **Admin Control Center**: [http://127.0.0.1:5050/admin](http://127.0.0.1:5050/admin)

---

## ⚠️ Notes on Large Files & Model Weights
- `clinicalbert_model/model.safetensors` (~413 MB) and `biats_chroma_db/chroma.sqlite3` (~243 MB) exceed GitHub's standard 100 MB single-file limit.
- When committing to GitHub, these files should either be tracked using **Git LFS** (`git lfs track "*.safetensors" "*.sqlite3"`), downloaded via Hugging Face on setup, or stored as GitHub Release assets.
