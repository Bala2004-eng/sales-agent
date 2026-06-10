# 🤖 Agentic AI Sales Follow-Up System

> A fully automated, production-ready AI SDR (Sales Development Representative) platform built with Python, FastAPI, LangGraph, and Google Gemini.

[![Python](https://img.shields.io/badge/Python-3.12-blue.svg)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-green.svg)](https://fastapi.tiangolo.com)
[![LangGraph](https://img.shields.io/badge/LangGraph-0.2.50-purple.svg)](https://langchain-ai.github.io/langgraph)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-blue.svg)](https://postgresql.org)

---

## 🎯 What It Does

This system replaces manual SDR (Sales Development Representative) work by autonomously:

1. **Capturing leads** from Google Forms via webhook
2. **Qualifying leads** using AI (BANT framework via Gemini)
3. **Sending personalized outreach emails** via Gmail API
4. **Scheduling Google Meet meetings** via Calendar API
5. **Sending automated reminders** (24h and 1h before)
6. **Tracking meeting outcomes** via admin dashboard
7. **Executing follow-up sequences** automatically

**Result**: 200 leads/month handled automatically vs. 40 manually → 5× capacity increase

---

## 🏗️ Architecture

```
Google Form → FastAPI Webhook → PostgreSQL
                                    ↓
                             LangGraph Pipeline
                            ┌─────────────────────┐
                            │ LeadQualificationAgent│ ← Gemini AI
                            │ EmailGenerationAgent  │ ← Gemini AI + Gmail
                            │ MeetingSchedulerAgent │ ← Google Calendar
                            │ ReminderAgent         │ ← APScheduler
                            │ PostMeetingAgent      │ ← Gemini AI + Gmail
                            │ FollowUpAgent         │ ← Gemini AI + Gmail
                            └─────────────────────────┘
                                    ↓
                             Jinja2 Admin UI
```

---

## 📁 Project Structure

```
sales-agent/
├── app/
│   ├── agents/          # LangGraph agent nodes
│   ├── api/             # FastAPI route handlers
│   ├── core/            # Config, database, logging
│   ├── credentials/     # Google OAuth files (gitignored)
│   ├── models/          # SQLAlchemy ORM models
│   ├── repositories/    # Database access layer
│   ├── schemas/         # Pydantic request/response models
│   ├── services/        # External service integrations
│   ├── templates/       # Jinja2 HTML templates
│   └── main.py          # FastAPI app factory
├── alembic/             # Database migrations
├── tests/               # Unit and integration tests
├── .env.example         # Environment variable template
├── requirements.txt     # Python dependencies
├── Dockerfile           # Docker image definition
├── docker-compose.yml   # Multi-service orchestration
└── README.md
```

---

## 🚀 Quick Start

### 1. Clone & Setup Environment

```bash
git clone https://github.com/yourname/sales-agent.git
cd sales-agent

# Create virtual environment
python -m venv venv
venv\Scripts\activate   # Windows

# Install dependencies
pip install -r requirements.txt
```

### 2. Configure Environment

```bash
# Copy template
copy .env.example .env

# Edit .env with your values
# Required: DATABASE_URL, GEMINI_API_KEY, SALES_REP_EMAIL
```

### 3. Setup Google OAuth Credentials

1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Create project → Enable Gmail API + Calendar API
3. Create OAuth 2.0 Credentials (Desktop App)
4. Download `credentials.json` → place in `app/credentials/`
5. Run once to generate token:
```bash
python -c "from app.services.gmail_service import _get_gmail_credentials; _get_gmail_credentials()"
```

### 4. Setup PostgreSQL

```sql
CREATE DATABASE sales_agent_db;
CREATE USER sales_agent_user WITH ENCRYPTED PASSWORD 'your_password';
GRANT ALL PRIVILEGES ON DATABASE sales_agent_db TO sales_agent_user;
\c sales_agent_db
GRANT ALL ON SCHEMA public TO sales_agent_user;
```

### 5. Run Migrations & Start Server

```bash
# Run Alembic migrations
alembic upgrade head

# Start development server
uvicorn app.main:app --reload --port 8000
```

Access:
- 🌐 App: http://localhost:8000
- 📋 Leads: http://localhost:8000/leads
- 📅 Meetings: http://localhost:8000/meetings
- 📖 API Docs: http://localhost:8000/docs

---

## 🐳 Docker Deployment

```bash
# Create credentials directory
mkdir -p app/credentials
# Copy your credentials.json and token.json here

# Build and start all services
docker-compose up --build -d

# View logs
docker-compose logs -f app

# Access pgAdmin at http://localhost:5050
# Email: admin@salesagent.local | Password: admin123
```

---

## 🔌 API Reference

### POST /webhook/google-form
Receive a lead from Google Form.

```json
{
  "first_name": "John",
  "last_name": "Smith",
  "email": "john@acme.com",
  "company": "Acme Inc.",
  "role": "Sales Manager",
  "team_size": 45,
  "pain_point": "We lose track of leads",
  "budget": "$2,000/month",
  "timeline": "3 months"
}
```

### GET /book/{lead_id}
Booking page (HTML) — leads click this from their email.

### POST /book/{lead_id}/confirm
Confirm a time slot.

```json
{
  "slot_datetime": "2026-06-16T14:00:00+05:30",
  "timezone": "Asia/Kolkata"
}
```

### POST /meeting-outcome
Log meeting outcome after a demo.

```json
{
  "meeting_id": 1,
  "outcome": "WON",
  "notes": "Very interested, sending proposal"
}
```

---

## 🤖 AI Agent Pipeline

| Agent | Trigger | AI Used |
|---|---|---|
| `LeadQualificationAgent` | Form submission | Gemini (BANT analysis) |
| `EmailGenerationAgent` | After qualification | Gemini (personalized copy) |
| `MeetingSchedulerAgent` | Lead books slot | Google Calendar API |
| `ReminderAgent` | APScheduler jobs | Gemini (reminder copy) |
| `PostMeetingAgent` | Outcome logged | Gemini (outcome email) |
| `FollowUpAgent` | Post-meeting | Gemini (sequence emails) |

---

## 📊 Database Schema

```
leads ──────────< lead_scores
leads ──────────< meetings ──────< meeting_reminders
leads ──────────< email_logs
leads ──────────< follow_up_tasks
sales_reps ─────< meetings
```

---

## 🧪 Running Tests

```bash
pytest tests/ -v
```

---

## ☁️ Deployment

### Railway (Recommended)
1. Push to GitHub
2. Connect Railway to repo
3. Add all `.env` variables in Railway dashboard
4. Deploy — auto-detects Dockerfile
5. Mount `credentials.json` and `token.json` as Railway volumes

### Render
1. New Web Service → Connect GitHub
2. Build: `pip install -r requirements.txt`
3. Start: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`

---

## 🔒 Production Security

- ✅ No secrets committed to Git
- ✅ Non-root Docker user
- ✅ Environment variables for all credentials
- ✅ Tenacity retry on all external API calls
- ✅ Global exception handler
- ✅ Loguru structured logging
- ✅ APScheduler with PostgreSQL job store (survives restarts)

---

## 🌐 Google Apps Script — Form Webhook

Add this to your Google Form to trigger the webhook:

```javascript
function onFormSubmit(e) {
  var data = {
    "first_name": e.values[1],
    "last_name": e.values[2],
    "email": e.values[3],
    "company": e.values[4],
    "role": e.values[5],
    "team_size": parseInt(e.values[6]) || null,
    "pain_point": e.values[7],
    "budget": e.values[8],
    "timeline": e.values[9],
    "source": "google_form"
  };

  var options = {
    "method": "post",
    "contentType": "application/json",
    "payload": JSON.stringify(data)
  };

  UrlFetchApp.fetch("https://your-app.railway.app/webhook/google-form", options);
}
```

---

## 📝 License

MIT License — free to use for portfolio and production projects.
