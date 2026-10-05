import hmac
import os
import time
import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from assignment.assignment_engine import AssignmentEngine
from database.dependencies import get_db
from services.repository.user_repository import UserRepository

router = APIRouter(prefix="/admin", tags=["Admin"])
security = HTTPBearer(auto_error=False)

# token -> {"username": str, "expires_at": float}
ACTIVE_TOKENS: dict[str, dict[str, Any]] = {}


def get_token_ttl_hours() -> float:
    return float(os.getenv("ADMIN_TOKEN_TTL_HOURS", "12"))


def get_admin_password() -> str | None:
    """סיסמת האדמין מגיעה אך ורק ממשתנה הסביבה ADMIN_PASSWORD."""
    env_password = os.getenv("ADMIN_PASSWORD", "").strip()
    return env_password or None


def create_admin_token(username: str) -> str:
    token = uuid.uuid4().hex
    ACTIVE_TOKENS[token] = {
        "username": username,
        "expires_at": time.time() + get_token_ttl_hours() * 3600,
    }
    return token


def _is_token_valid(token: str) -> bool:
    info = ACTIVE_TOKENS.get(token)
    if not info:
        return False
    if info["expires_at"] < time.time():
        ACTIVE_TOKENS.pop(token, None)
        return False
    return True


def get_current_admin(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    db: Session = Depends(get_db),
):
    if not credentials or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")

    token = credentials.credentials
    if not token or not _is_token_valid(token):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")

    return {"username": ACTIVE_TOKENS[token]["username"], "db": db}


@router.post("/login")
def admin_login(payload: dict[str, Any]):
    username = "admin"  # Username is always "admin"
    password = (payload.get("password") or "").strip()
    configured_password = get_admin_password()

    if not configured_password:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Admin login is not configured. Set ADMIN_PASSWORD in the server environment.",
        )

    if not password:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Password is required")

    if not hmac.compare_digest(password, configured_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid password")

    token = create_admin_token(username)
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": int(get_token_ttl_hours() * 3600),
        "message": "Admin authenticated successfully",
    }


@router.post("/logout")
def admin_logout(credentials: HTTPAuthorizationCredentials | None = Depends(security)):
    if credentials and credentials.credentials:
        ACTIVE_TOKENS.pop(credentials.credentials, None)
    return {"message": "Logged out"}


@router.get("/dashboard")
def admin_dashboard(admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    users = UserRepository(db).get_all()
    credit_users = [user for user in users if (user.Credit or 0) > 0]

    return {
        "admin": admin["username"],
        "registered_count": len(users),
        "credit_users_count": len(credit_users),
        "credit_numbers": [float(user.Credit) for user in credit_users],
    }


@router.get("/users")
def admin_users(admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    users = UserRepository(db).get_all()
    return [
        {
            "UserID": user.UserID,
            "Name": user.Name,
            "Phone": user.Phone,
            "Email": user.Email,
            "Credit": float(user.Credit) if user.Credit is not None else 0,
        }
        for user in users
    ]


@router.get("/registrations/count")
def admin_registration_count(admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    count = UserRepository(db).get_all()
    return {"registered_count": len(count)}


@router.post("/assignments/run")
def admin_run_assignment(payload: dict[str, Any], admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    vacation_id = payload.get("vacation_id")
    hotel_id = payload.get("hotel_id")

    if vacation_id is None:
        raise HTTPException(status_code=400, detail="vacation_id is required")

    try:
        engine = AssignmentEngine(db)
        result = engine.run(vacation_id=vacation_id, hotel_id=hotel_id)
        return {"message": "Assignment algorithm started", "result": result}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
