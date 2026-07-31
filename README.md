# AI Interviewer (Intervue)

AI-powered technical mock interview app for software engineers. Practice six rounds of DSA, backend, database, and system design questions with follow-ups and a final score report.

## Features

- 6-round technical mock interview
- Email/password login before starting
- Resume upload or pasted resume text for personalized questions
- Gemini-generated questions when `GEMINI_API_KEY` is configured
- Browser voice input and question read-aloud support
- One active interview per logged-in email
- Follow-up questions when answers need more depth
- Local rubric scoring when no Gemini key is configured
- Final feedback report with automatic email delivery and download

## Quick Start (Windows)

1. **Backend** - double-click `start-backend.bat` or run:

```powershell
cd backend
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

2. **Frontend** - double-click `start-frontend.bat` or run:

```powershell
cd frontend
npm install
npm start
```

3. Open **http://localhost:3000** in your browser.

Chrome or Edge is recommended for browser speech recognition.

## Environment

Copy `backend/.env.example` to `backend/.env` and add your Gemini key:

```env
GEMINI_API_KEY=your_key_here
GEMINI_MODEL=gemini-3.5-flash-lite
```

When `GEMINI_API_KEY` is present, question generation is strict AI mode. If Gemini fails, the backend returns an error instead of silently generating local fallback questions.
`gemini-3.5-flash-lite` is the recommended default for fast question generation. You can use `gemini-3.5-flash`, but Google may return temporary 503 high-demand errors for that model.

To email report cards automatically, add SMTP settings:

```env
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=your_email@example.com
SMTP_PASSWORD=your_app_password
SMTP_FROM_EMAIL=your_email@example.com
SMTP_USE_TLS=true
```

Copy `frontend/.env.example` to `frontend/.env`:

```env
REACT_APP_BACKEND_URL=http://localhost:8000
```

For deployment, set backend CORS to your live frontend URL:

```env
CORS_ORIGINS=https://your-frontend-domain.vercel.app
```

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/health` | Health check |
| POST | `/api/auth/signup` | Create an account |
| POST | `/api/auth/login` | Log in and receive a bearer token |
| POST | `/api/interview/start` | Start a new interview with multipart form fields: `candidate_name`, `target_role`, `difficulty`, plus `resume_file` or `resume_text` |
| POST | `/api/interview/message` | Submit an answer |
| GET | `/api/interview/session/{session_id}` | Restore an active interview |
| GET | `/api/interview/report/{session_id}` | Get final report |
| GET | `/api/interview/report/{session_id}/download` | Download the report card as HTML |

## Folder Layout

- `backend/` - FastAPI app, interview engine, Gemini evaluator
- `frontend/` - React UI
