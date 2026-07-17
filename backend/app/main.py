from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config.settings import settings
from app.routers.auth import router as auth_router
from app.routers.health import router as health_router
from app.routers.interview import router as interview_router

app = FastAPI(title="AI Interviewer Backend")

# CORS Configuration: यह लिस्ट तुम्हारे Vercel फ्रंटएंड को बैकएंड से बात करने की अनुमति देगी
origins = [
    "https://ai-interview-app-smoky.vercel.app",  # तुम्हारा लाइव Vercel लिंक
    "http://localhost:3000",                      # लोकल React टेस्टिंग के लिए
    "http://localhost:5173",                      # अगर Vite यूज़ कर रहे हो
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router)
app.include_router(auth_router)
app.include_router(interview_router)


@app.get("/")
def root() -> dict[str, object]:
    return {
        "message": "AI Interviewer backend is running",
        "gemini_evaluation_enabled": bool(settings.gemini_api_key),
    }