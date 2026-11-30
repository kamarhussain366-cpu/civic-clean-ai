import hashlib
import re
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel
from ..database import get_db
from ..models.user import UserResponse

router = APIRouter(prefix="/api/auth", tags=["auth"])


def hash_password(password: str) -> str:
    salt = "civic_clean_ai_secure_salt_2026"
    return hashlib.sha256((salt + password).encode("utf-8")).hexdigest()


class SignupRequest(BaseModel):
    name: str
    email: str
    password: str
    role: str = "citizen"  # "citizen" or "mcd_staff"


class LoginRequest(BaseModel):
    email: str
    password: str


@router.post("/signup", response_model=UserResponse)
def signup(payload: SignupRequest):
    normalized_email = payload.email.lower().strip()
    if "@" not in normalized_email or "." not in normalized_email:
        raise HTTPException(status_code=400, detail="Invalid email address format.")
    
    if len(payload.password) < 4:
        raise HTTPException(status_code=400, detail="Password must be at least 4 characters.")

    role = payload.role if payload.role in ["citizen", "mcd_staff"] else "citizen"
    
    # Module 6 requirement: Default score for Citizen = 60 (Smoothed Baseline), Staff = 0
    reputation_score = 60 if role == "citizen" else 0
    hashed_pwd = hash_password(payload.password)

    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM users WHERE email = ?;", (normalized_email,))
        if cursor.fetchone():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="An account with this email already exists."
            )

        cursor.execute(
            """
            INSERT INTO users (name, email, password_hash, role, reputation_score)
            VALUES (?, ?, ?, ?, ?);
            """,
            (payload.name.strip(), normalized_email, hashed_pwd, role, reputation_score)
        )
        conn.commit()
        new_id = cursor.lastrowid
        
        cursor.execute("SELECT id, name, email, role, reputation_score FROM users WHERE id = ?;", (new_id,))
        row = cursor.fetchone()
        return UserResponse.from_row(row)


@router.post("/login", response_model=UserResponse)
def login(payload: LoginRequest):
    normalized_email = payload.email.lower().strip()
    hashed_pwd = hash_password(payload.password)

    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, name, email, password_hash, role, reputation_score FROM users WHERE email = ?;",
            (normalized_email,)
        )
        row = cursor.fetchone()
        if not row or row["password_hash"] != hashed_pwd:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password."
            )

        return UserResponse.from_row(row)