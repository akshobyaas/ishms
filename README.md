# Intelligent System Health Monitoring System (ISHMS)

A real-time system telemetry and anomaly detection platform built with Django. ISHMS continuously monitors CPU usage, memory consumption, temperature, and power draw — and uses a machine learning model to automatically detect anomalies and diagnose their root cause.

---

## Screenshots

All screenshots are from a live run on real hardware data. The suspicious and anomaly states were produced by putting real load on the CPU.

### Dashboard — Normal
![Dashboard Normal](screenshots/dashboard_normal.png)

### Dashboard — Suspicious (rising CPU trend)
![Dashboard Suspicious](screenshots/dashboard_suspicious.png)

### Dashboard — Anomalies Detected
Repeated CPU swings flagged as **CPU Instability Detected**; each anomaly is marked with a red ✕ on the live trace.
![Dashboard Anomaly](screenshots/dashboard_anomaly.png)

### Live Readings Panel
![Metrics Panel](screenshots/metrics_panel.png)

### Anomaly Events
![Anomaly Events](screenshots/anomaly_events.png)

### Reading History
![Reading History](screenshots/history.png)

### Manual Test
![Manual Test](screenshots/manual_test.png)

### CSV Upload & Offline Analysis
![CSV Upload](screenshots/csv_upload.png)

---

## Features

- **Real-time monitoring** — collects system metrics every 2 seconds via `psutil`
- **ML-based anomaly detection** — an unsupervised `IsolationForest` learns this machine's normal behaviour from its own history and flags readings that don't fit
- **Root cause analysis** — rule-based engine identifies Memory Leak, CPU Instability, Overheating, Power Spike, or System Overload
- **Live dashboard** — browser-based UI with real-time charts, current metrics, and anomaly history; chart range switchable between the last 10, 30 or 100 readings
- **Collector health** — if no new reading arrives for 15 seconds, the dashboard greys out the values and shows *Collector offline — last reading … ago* instead of stale "live" data
- **Local time** — readings are stored in UTC and shown in your computer's local time
- **Offline analysis** — upload a CSV file (click or drag-and-drop) to run anomaly analysis without live collection
- **Manual testing** — enter custom CPU/memory/temperature/power values and get an instant prediction
- **Data export** — download all collected readings as a CSV file (oldest first, so it can be re-uploaded)
- **Responsive** — adapts to laptops, tablets and phones
- **Accessible** — built to WCAG 2.1 AA: readable contrast, full keyboard use with visible focus, labelled controls, screen-reader announcements, and reduced motion when the OS asks for it
- **Resilient collector** — a failed reading is logged and skipped instead of stopping monitoring
- **Automatic cleanup** — readings older than 30 days (configurable) are deleted, so the database stays a steady size
- **REST API** — all data accessible via clean JSON endpoints

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Django 5.2 |
| Database | SQLite |
| ML Model | scikit-learn (IsolationForest) |
| Data Processing | pandas |
| System Metrics | psutil |
| Sensor Data (optional) | LibreHardwareMonitor |
| Frontend | HTML, CSS, JavaScript, Chart.js |

---

## Project Structure

```
ishms/
├── manage.py                          # Django entry point
├── run.py                             # Starts collector + server together
├── requirements.txt
├── screenshots/                       # README screenshots
├── telemetry/                         # Django project config
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
└── dashboard/                         # Main Django app
    ├── models.py                      # TelemetryReading database model
    ├── tests.py                       # Unit and API tests
    ├── views.py                       # All API endpoints and dashboard view
    ├── urls.py                        # URL routing
    ├── core/                          # Pure logic — no Django dependency
    │   ├── data_collector.py          # Reads CPU, memory, temperature, power
    │   ├── analyzer.py                # Orchestrates ML + rule-based detection
    │   ├── ml_model.py                # IsolationForest train, save and predict
    │   ├── root_cause.py              # Rule-based root cause diagnosis
    │   └── offline_analyzer.py        # CSV upload analysis
    ├── services/                      # Business logic layer
    │   ├── analysis_service.py        # run_analyze() — bridges collector and ML
    │   └── monitoring_service.py      # get_history() — paginated DB queries
    ├── management/commands/
    │   └── collect_telemetry.py       # Custom Django command for data collection
    ├── migrations/
    └── templates/dashboard/
        └── index.html                 # Dashboard UI
```

---

## Getting Started

### Prerequisites

- Python 3.10 or higher
- pip

### Installation

```bash
# 1. Clone the repository
git clone https://github.com/akshobyaas/ishms.git
cd ishms

# 2. Create and activate a virtual environment
python -m venv venv

# Windows
venv\Scripts\activate

# Mac / Linux
source venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Start the application (applies database migrations automatically)
python run.py
```

Then open **http://127.0.0.1:8000** in your browser.

`run.py` options:

| Option | Default | Description |
|---|---|---|
| `--port` | `8000` | Port for the dashboard — use another if 8000 is taken (e.g. by Docker) |
| `--interval` | `2` | Seconds between readings |

```bash
python run.py --port 8010 --interval 5
```

---

## Running Components Separately

If you want to run the collector and web server in separate terminals:

```bash
# Terminal 1 — Web server
python manage.py runserver

# Terminal 2 — Data collector
python manage.py collect_telemetry

# With custom interval (default is 2 seconds)
python manage.py collect_telemetry --interval 5
```

---

## API Reference

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/latest/` | Latest readings for live charts and current metric values, including `age_seconds` of the newest reading |
| GET | `/api/anomalies/` | Last 20 detected anomaly events |
| GET | `/api/stats/` | All-time statistics — totals, averages, anomaly rate |
| GET | `/api/history/` | Paginated and filterable reading history |
| GET | `/api/export/` | Download all readings as a CSV file |
| POST | `/api/manual-test/` | Run anomaly detection on custom input values |
| POST | `/api/upload-csv/` | Upload a CSV file for offline analysis |

---

## How It Works

### Data Collection
`psutil` reads CPU and memory every 2 seconds. Temperature and power are sourced from LibreHardwareMonitor if it is running, otherwise estimated from CPU load as a fallback. If LibreHardwareMonitor can't be reached, the collector waits 60 seconds before checking again, so readings stay on schedule.

### Anomaly Detection
Detection combines an unsupervised ML model with rule-based diagnosis:

- **IsolationForest (ML)** — once 30 readings exist, a model is trained on the most recent 500 readings and retrained every 50 new readings. It needs no labels: it learns what is normal *for this machine* and scores how far each new reading departs from that. The model is saved to `ishms_model.joblib`, so the collector and the web server share it and it survives restarts. If the database is reset, the saved model is detected as stale and retrained. Only readings where some metric is *above* its recent median count, since running quieter than usual isn't a problem.
- **Rules** — explain *what kind* of problem it is. Pattern rules look at the last 30 readings; threshold rules look at the current reading.

| Status | When |
|---|---|
| Normal | Nothing unusual |
| Suspicious | ML says the reading is unusual but no rule explains it, CPU is swinging, or CPU/memory is clearly climbing |
| Memory Leak Suspected | Memory rose ≥ 5 points over the last 30 readings, mostly step by step |
| CPU Instability Detected | ML flags the reading **and** CPU swings > 10 points per reading on average |
| Abnormal Thermal Rise | Temperature > 80 °C |
| Power Spike Detected | Power > 300 W |
| Confirmed Anomaly | CPU and memory both > 85 % (system overload) |

Before the model is trained, the rules run on their own.

### Data Retention
At one reading every 2 seconds the collector stores about 43,000 readings a day. To stop the database growing forever, the collector deletes readings older than `ISHMS_RETENTION_DAYS` (30 by default, about 1.3 million readings) when it starts and once an hour after that. SQLite reuses the freed space, so the file settles at a steady size instead of growing.

```bash
# Keep a week of readings
ISHMS_RETENTION_DAYS=7 python run.py          # Mac / Linux
$env:ISHMS_RETENTION_DAYS=7; python run.py    # Windows PowerShell
```

### Root Cause Analysis
Each diagnosis includes the cause, a short explanation (for example "Memory rose 12.4 points over the last 30 readings") and a confidence score.

---

## Real Sensor Data (Optional)

By default, temperature and power are **estimated from CPU load**, and the dashboard marks them `SIMULATED`. In that mode they carry no information beyond CPU, and the overheating and power-spike rules can't trigger from live data (you can still test them with Manual Test). To get real sensor readings on Windows, download and run [LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor) with its web server enabled on port `8085`. ISHMS will automatically detect and use it.

---

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `DJANGO_SECRET_KEY` | dev key | Set a strong random key before deploying |
| `DEBUG` | `true` | Set to `false` in production |
| `ALLOWED_HOSTS` | `127.0.0.1,localhost` | Comma-separated list of allowed hosts |
| `ISHMS_RETENTION_DAYS` | `30` | Days of readings to keep; older ones are deleted at collector start-up and hourly. `0` keeps everything |
| `ISHMS_MODEL_PATH` | `ishms_model.joblib` in the project folder | Where the trained model is saved |

---

## Running Tests

```bash
python manage.py test dashboard
```

---

## License

This project is licensed under the MIT License.