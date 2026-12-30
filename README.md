# InterviewMate AI

Backend foundation for the InterviewMate AI FastAPI application.

## Setup

Create and activate a virtual environment, install dependencies, copy the
environment template, and start the development server:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

The health endpoint is available at `http://127.0.0.1:8000/health`.
