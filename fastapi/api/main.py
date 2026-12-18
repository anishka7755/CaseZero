import os
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Absolute imports (No dots!)
import models
from database import engine
from routers import auth, ai_generator 


# Ensure tables are dynamically built in SQLite
load_dotenv()

REQUIRED_ENV_VARS = ("AUTH_SECRET_KEY", "AUTH_ALGORITHM", "GEMINI_API_KEY")
_missing = [var for var in REQUIRED_ENV_VARS if not os.getenv(var)]
if _missing:
    raise RuntimeError(
        f"Missing required environment variable(s): {', '.join(_missing)}. "
        "Copy fastapi/.env.example to fastapi/api/.env and fill them in."
    )

models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="CaseZero API", version="0.2.0")

ALLOWED_ORIGINS = [o.strip() for o in os.getenv("FRONTEND_ORIGINS", "http://localhost:3000").split(",") if o.strip()]

# --- CORS CONFIGURATION ---
# This allows your Next.js frontend to securely talk to this API
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- ROUTER PLUGINS ---
# This plugs your separate endpoint files into the main engine
app.include_router(auth.router)
app.include_router(ai_generator.router)

# Health check endpoint just to verify the server is breathing
@app.get("/")
def root():
    return {"status": "CaseZero API is online and waiting for generation requests."}

@app.get("/health")
def health_check():
    return {"status": "ok"}