from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect, text

# Absolute imports (No dots!)
import models
from database import engine, SessionLocal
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


def _ensure_user_created_at_column() -> None:
    """Add users.created_at if migrating an older SQLite DB created without it."""
    inspector = inspect(engine)
    if "users" in inspector.get_table_names():
        cols = {c["name"] for c in inspector.get_columns("users")}
        if "created_at" not in cols:
            with engine.begin() as conn:
                conn.execute(text("ALTER TABLE users ADD COLUMN created_at DATETIME"))


def _seed_cases_if_empty(db) -> None:
    if db.query(models.Case).count() > 0:
        return
    seed_path = Path(__file__).resolve().parent / "seed_data" / "cases.json"
    if not seed_path.exists():
        return
    cases_data = json.loads(seed_path.read_text(encoding="utf-8"))
    for item in cases_data:
        case_row = models.Case(
            title=item["title"],
            theme=item["theme"],
            backstory=item["backstory"],
            cover_image_url=item.get("cover_image_url"),
        )
        db.add(case_row)
        db.flush()
        for sus in item["suspects"]:
            db.add(models.Suspect(
                case_id=case_row.id,
                name=sus["name"],
                description=sus["description"],
                alibi=sus["alibi"],
                threat_level=sus["threat_level"],
                is_guilty=1 if sus.get("is_guilty") else 0,
            ))
        for ev in item["evidence"]:
            db.add(models.Evidence(
                case_id=case_row.id,
                name=ev["name"],
                description=ev["description"],
                cipher_word=ev["cipher_word"].upper(),
                hint=ev["hint"],
            ))
    db.commit()


def _cleanup_expired_guests(db) -> None:
    cutoff = datetime.now(timezone.utc) - timedelta(days=7)
    expired_ids = [
        u.id
        for u in db.query(models.User)
        .filter(
            models.User.username.like("guest_%"),
            models.User.created_at.isnot(None),
            models.User.created_at < cutoff,
        )
        .all()
    ]
    if not expired_ids:
        return
    db.query(models.CaseProgress).filter(models.CaseProgress.user_id.in_(expired_ids)).delete(synchronize_session=False)
    db.query(models.ChatMessage).filter(models.ChatMessage.user_id.in_(expired_ids)).delete(synchronize_session=False)
    db.query(models.UserCaseStatus).filter(models.UserCaseStatus.user_id.in_(expired_ids)).delete(synchronize_session=False)
    db.query(models.User).filter(models.User.id.in_(expired_ids)).delete(synchronize_session=False)
    db.commit()


models.Base.metadata.create_all(bind=engine)
_ensure_user_created_at_column()
with SessionLocal() as _startup_db:
    _seed_cases_if_empty(_startup_db)
    _cleanup_expired_guests(_startup_db)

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
