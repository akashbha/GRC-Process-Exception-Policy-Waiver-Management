# GRC Exception & Policy Waiver Management

**Societe Generale Hackathon — PS1**

deployment

https://grc-exception-manager.vercel.app/

A comprehensive, full-stack enterprise platform designed to centralize, track, score, and audit security policy exceptions across an organization. 

## 🎯 The Problem
Up to 30% of security breaches exploit undocumented or poorly managed policy exceptions. Historically, these exceptions are managed via chaotic email chains and static Excel spreadsheets, leading to compliance violations, expired waivers remaining active, and severe blind spots in enterprise risk management.

## 🚀 Key Features
- **Centralized Exception Registry:** A single source of truth for all enterprise waivers, replacing manual spreadsheets.
- **Automated Lifecycle Management:** A 7-state machine (Requested, Reviewed, Approved, Active, Renewal, Revoked, Expired) with a strict, immutable audit trail.
- **Risk Scoring & Anomaly Engine:** Automatically scores exceptions based on base risk, duration, and accumulation. Detects operational anomalies (e.g., stalled reviews, overdue renewals).
- **Executive Dashboard:** A responsive React-based dashboard featuring a dynamic risk concentration heatmap, compliance exposure metrics, and portfolio insights.
- **Automated Alerts & Escalation:** Celery-driven background tasks continuously monitor expirations and trigger necessary alerts.
- **Compliance Mapping:** Dynamic exposure tracking across major frameworks (NIST, GDPR, CIS, PCI-DSS, SOX).
- **One-Click Audit Reports:** Automatically generate comprehensive, compliance-ready PDF reports of the exception portfolio.

## 🛠️ Technology Stack
- **Backend:** Python, FastAPI, PostgreSQL, Celery
- **Frontend:** React, Vite, Tailwind CSS, Recharts
- **Task Queue / Caching:** Redis
- **AI/ML Integration:** Google Gemini 2.5 Flash (for risk narratives)
- **Containerization:** Docker & Docker Compose

---

## ⚙️ How to Run the Project (Recommended: Docker)

The easiest and most reliable way to run the entire stack (Database, Cache, Backend, Frontend, and Background Workers) is using Docker Compose.

### Prerequisites
- Docker & Docker Compose installed
- A Gemini API Key (Get it from [Google AI Studio](https://aistudio.google.com/apikey))

### Steps

1. **Clone the Repository**
   ```bash
   git clone <your-repo-url>
   cd grc-exception-manager
   ```

2. **Configure Environment Variables**
   Create your `.env` file from the provided example:
   ```bash
   cp .env.example .env
   ```
   Open the `.env` file and insert your `GEMINI_API_KEY`. 

3. **Spin up the Infrastructure**
   Build and start all containers in detached mode:
   ```bash
   docker compose up -d --build
   ```

4. **Initialize the Dataset (First Run Only)**
   Once the containers are running, ingest the initial CSV data and run the risk scoring engine by executing the setup script inside the backend container:
   ```bash
   docker exec -it grc-exception-manager-fastapi-1 python run_setup.py
   ```

5. **Access the Application**
   - **Frontend Dashboard:** [http://localhost:5173](http://localhost:5173)
   - **FastAPI Swagger Docs:** [http://localhost:8000/docs](http://localhost:8000/docs)

---

## 🔧 Manual Setup (Without Docker)

If you prefer to run the services locally on your machine:

1. **Install Python Dependencies**
   ```bash
   pip install -r requirements.txt
   ```

2. **Set up PostgreSQL and Redis**
   Ensure both are running locally. Update your `.env` file with the correct connection strings:
   ```env
   DATABASE_URL=postgresql://user:password@localhost:5432/grc_db
   REDIS_URL=redis://localhost:6379/0
   ```

3. **Run the Setup Pipeline**
   ```bash
   python run_setup.py
   ```

4. **Start the Backend Servers**
   In terminal 1 (FastAPI):
   ```bash
   uvicorn api.main:app --reload --port 8000
   ```
   In terminal 2 (Celery Worker):
   ```bash
   celery -A backend.celery_app worker --loglevel=info
   ```

5. **Start the Frontend**
   In terminal 3:
   ```bash
   cd frontend
   npm install
   npm run dev
   ```

---

## 📊 Sample Data & Anomalies
The project includes a sample dataset containing 600 exception records spanning 365 days. 
The internal anomaly engine automatically scans and detects:
- `EXPIRED_ACTIVE_EXCEPTION`: The end date has passed, but the status was never updated.
- `CRITICAL_RISK_EXCEPTION`: Waivers that breached the critical risk threshold.
- `LONG_RUNNING_EXCEPTION`: Waivers active for >180 days without a formal renewal process.
- `STALLED_REVIEW`: Requests stuck in the review queue for >30 days.
