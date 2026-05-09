from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.auth import hash_password
from app.database import ensure_table_exists, get_table
from app.repository import create_user, get_user_by_email
from app.routers import auth as auth_router
from app.routers import candidates as candidates_router

app = FastAPI(title="Candidate Scoring and Reviewing System Backend")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup():
    ensure_table_exists()
    table = get_table()
    if not get_user_by_email(table, "admin@techkraft.com"):
        create_user(
            table,
            email="admin@techkraft.com",
            password_hash=hash_password("admin123"),
            role="admin",
        )


app.include_router(auth_router.router)
app.include_router(candidates_router.router)


@app.get("/")
async def root():
    return {"message": "Candidate Scoring and reviewing system backend"}


@app.get("/health")
async def health_check():
    return {"status": "ok"}
