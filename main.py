from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from dotenv import load_dotenv
import os

load_dotenv()

ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD")
app = FastAPI(
    title="Smart Stay API",
    version="1.0.0"
)

allowed_origins = [
    "http://localhost",
    "http://127.0.0.1",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]

extra_origins = os.getenv("CORS_ALLOW_ORIGINS", "")
if extra_origins.strip():
    allowed_origins.extend(
        [origin.strip() for origin in extra_origins.split(",") if origin.strip()]
    )

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
# ==========================
# IMPORT ROUTERS
# ==========================

from controllers.UserController import router as users_router
from controllers.HotelController import router as hotels_router
from controllers.RoomController import router as rooms_router
from controllers.VacationController import router as vacations_router
from controllers.AssignmentController import router as assignments_router
from controllers.GroupController import router as groups_router
from controllers.GroupMembersController import router as group_members_router
from controllers.WorkerController import router as workers_router
from controllers.PermissionsController import router as permissions_router
from controllers.PreferencesController import router as preferences_router
from controllers.VacationersCustomersController import router as vacationers_router
from controllers.PlacementController import router as placements_router
from controllers.CustomerPreferencesController import router as customer_preferences_router
from controllers.HotelPreferencesController import router as hotel_preferences_router
from controllers.RoomPreferencesController import router as room_preferences_router
from controllers.PreferencePriceController import router as preference_price_router
from controllers.PriceController import router as price_router
from controllers.PartnerRequestsController import router as partner_requests_router
from controllers.BotController import router as bot_router
from controllers.AdminController import router as admin_router

@app.post("/chat/message")
def chat_message(payload: dict):
    message = (payload.get("message") or "").strip()
    if not message:
        raise HTTPException(status_code=400, detail="Message is required")

    from datetime import datetime
    from bot.bot import BOT_NAME, answer_registration_message, build_bot_context
    from controllers.BotController import SESSIONS

    session_id = payload.get("session_id")
    if session_id is None:
        session_id = 1

    session = SESSIONS.get(session_id)
    if not session:
        session = {
            "SessionID": session_id,
            "UserID": None,
            "VacationID": payload.get("vacation_id"),
            "GroupID": payload.get("group_id"),
            "Phone": payload.get("phone") or "",
            "Status": "IN_PROGRESS",
            "CurrentQuestionID": None,
            "CreatedAt": datetime.utcnow(),
            "UpdatedAt": datetime.utcnow(),
            "answers": [],
        }
        SESSIONS[session_id] = session

    session["Status"] = "IN_PROGRESS"
    session["UpdatedAt"] = datetime.utcnow()

    context = build_bot_context(
        session_id=session_id,
        phone=session.get("Phone"),
        registration_type=payload.get("registration_type"),
        user_name=payload.get("user_name"),
        current_question={"id": session.get("CurrentQuestionID")},
        next_question={},
        vacation={"vacation_id": session.get("VacationID")},
        hotel={},
        preference_inventory=[],
        db_answers={},
        missing_required_fields=[],
        final_confirmation_ready=False,
        partner_request={},
    )

    reply = answer_registration_message(message, context)

    return {
        "bot_name": BOT_NAME,
        "reply": reply,
        "session_id": session_id,
        "next_question": None,
    }

# ==========================
# REGISTER ROUTERS
# ==========================

app.include_router(users_router)
app.include_router(hotels_router)
app.include_router(rooms_router)
app.include_router(vacations_router)
app.include_router(groups_router)
app.include_router(group_members_router)
app.include_router(workers_router)
app.include_router(permissions_router)
app.include_router(preferences_router)
app.include_router(vacationers_router)
app.include_router(placements_router)
app.include_router(assignments_router)
app.include_router(customer_preferences_router)
app.include_router(hotel_preferences_router)
app.include_router(room_preferences_router)
app.include_router(preference_price_router)
app.include_router(price_router)
app.include_router(partner_requests_router)
app.include_router(bot_router)
app.include_router(admin_router)

@app.exception_handler(IntegrityError)
async def integrity_error_handler(request: Request, exc: IntegrityError):
    return JSONResponse(
        status_code=409,
        content={"detail": "Database integrity error", "error": str(exc.orig)},
        headers={
            "Access-Control-Allow-Origin": request.headers.get("origin", "*"),
            "Access-Control-Allow-Credentials": "true",
        },
    )

@app.get("/")
def root():
    return {"message": "Smart Stay API Running"}
