import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from sqlalchemy.exc import IntegrityError

load_dotenv()

PERMISSION_TYPES = ("ADMIN", "SECRETARY", "GROUP_MANAGER")


def ensure_permission_types() -> None:
    """מוודא ששלושת סוגי ההרשאה קיימים — כך רשימת ההרשאות במסך המזכירות אינה ריקה."""
    from database.dependencies import SessionLocal
    from models import Permission

    db = SessionLocal()
    try:
        # AuthorizationType נשמר כחבר ב-PermissionTypeEnum — משווים לפי הערך (מחרוזת)
        existing = {
            getattr(row.AuthorizationType, "value", row.AuthorizationType)
            for row in db.query(Permission).all()
        }
        for permission_type in PERMISSION_TYPES:
            if permission_type not in existing:
                db.add(Permission(AuthorizationType=permission_type))
        db.commit()
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_permission_types()
    yield


app = FastAPI(
    title="Smart Stay API",
    version="1.0.0",
    lifespan=lifespan,
)

# פרודקשן: השרת מגיש את האתר ואת ה-API מאותו מקור, ולכן אין צורך ב-CORS.
# רשימת המקורות המורשים מגיעה ממשתנה הסביבה CORS_ALLOW_ORIGINS (מופרד בפסיקים);
# ב-development מאפשרים גם את שרת הפיתוח של Vite.
APP_ENV = os.getenv("APP_ENV", "development").strip().lower()
IS_DEVELOPMENT = APP_ENV not in {"production", "prod"}

allowed_origins: list[str] = []
extra_origins = os.getenv("CORS_ALLOW_ORIGINS", "")
if extra_origins.strip():
    allowed_origins.extend(
        [origin.strip() for origin in extra_origins.split(",") if origin.strip()]
    )

dev_origin_regex = None
if IS_DEVELOPMENT:
    allowed_origins.extend(
        [
            "http://localhost",
            "http://127.0.0.1",
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ]
    )
    dev_origin_regex = r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$"

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_origin_regex=dev_origin_regex,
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
from controllers.PublicController import router as public_router

# ==========================
# REGISTER ROUTERS
# ==========================
# כל נתיבי ה-API נמצאים תחת /api — כך ה-Frontend פונה תמיד ל-/api/...,
# ובפרודקשן השרת מגיש את האתר ואת ה-API מאותו מקור (בלי בעיות CORS).
API_PREFIX = "/api"

for api_router in (
    public_router,
    users_router,
    hotels_router,
    rooms_router,
    vacations_router,
    groups_router,
    group_members_router,
    workers_router,
    permissions_router,
    preferences_router,
    vacationers_router,
    placements_router,
    assignments_router,
    customer_preferences_router,
    hotel_preferences_router,
    room_preferences_router,
    preference_price_router,
    price_router,
    partner_requests_router,
    bot_router,
    admin_router,
):
    app.include_router(api_router, prefix=API_PREFIX)


# תרגום הודעות הוולידציה של FastAPI לעברית — הגולמיות באנגלית (כמו "Field required")
# מוצגות למשתמשת במסכי הניהול ומבלבלות אותה.
VALIDATION_MESSAGES = {
    "missing": "שדה חובה חסר",
    "string_type": "צריך להזין טקסט",
    "int_parsing": "צריך להזין מספר שלם",
    "int_type": "צריך להזין מספר שלם",
    "float_parsing": "צריך להזין מספר",
    "float_type": "צריך להזין מספר",
    "bool_parsing": "ערך לא תקין",
    "bool_type": "ערך לא תקין",
    "date_from_datetime_parsing": "תאריך לא תקין",
    "date_parsing": "תאריך לא תקין",
    "date_type": "תאריך לא תקין",
    "json_invalid": "גוף הבקשה אינו JSON תקין",
    "string_too_long": "הטקסט ארוך מדי",
}


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    errors = []
    for error in exc.errors():
        # המיקום: פרמטר בכתובת (query) או שדה בגוף הבקשה.
        location = [str(part) for part in error.get("loc", ()) if part not in ("body", "query", "path")]
        field = " ← ".join(location)
        message = VALIDATION_MESSAGES.get(error.get("type", ""), "ערך לא תקין")
        errors.append({"field": field, "message": message, "type": error.get("type")})
    summary = "הנתונים שנשלחו אינם תקינים: " + "; ".join(
        f"{error['field']}: {error['message']}" if error["field"] else error["message"]
        for error in errors
    )
    return JSONResponse(
        status_code=422,
        content={"detail": summary, "errors": errors},
        headers={
            "Access-Control-Allow-Origin": request.headers.get("origin", "*"),
            "Access-Control-Allow-Credentials": "true",
        },
    )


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


@app.get(f"{API_PREFIX}/health")
def health():
    return {"status": "ok", "service": "Smart Stay API"}


# ==========================
# FRONTEND (production build)
# ==========================
# אחרי `npm run build` בתיקיית frontend/dist, השרת מגיש את האתר עצמו.
# ב-dev האתר רץ ב-Vite (פורט 5173) ומדבר עם ה-API דרך proxy.
# ההגדרה רשומה אחרונה כדי לא להסתיר את נתיבי ה-API.
FRONTEND_DIST = os.path.join(os.path.dirname(__file__), "frontend", "dist")


class SpaStaticFiles(StaticFiles):
    """StaticFiles שיודע להחזיר את index.html עבור נתיבי React Router.

    בקשה ל-/register או /admin/assignment היא עמוד של האפליקציה ולא קובץ —
    במקום 404 מחזירים את ה-SPA, וה-Router מציג את העמוד המתאים.
    """

    async def get_response(self, path: str, scope):
        # נתיב API שלא קיים — 404 של JSON ולא עמוד מהאתר.
        # (ב-Starlette הנתיב מגיע עם המפריד של המערכת, לכן מנרמלים.)
        normalized = path.replace("\\", "/")
        if normalized == "api" or normalized.startswith("api/"):
            raise StarletteHTTPException(status_code=404, detail="Not Found")

        try:
            response = await super().get_response(path, scope)
        except StarletteHTTPException as exc:
            if exc.status_code != 404:
                raise
            response = None
        if response is not None and response.status_code != 404:
            return response
        if scope["method"] not in ("GET", "HEAD"):
            raise StarletteHTTPException(status_code=404)
        return await super().get_response("index.html", scope)


if os.path.isdir(FRONTEND_DIST):
    app.mount("/", SpaStaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
else:

    @app.get("/")
    def root():
        return {
            "message": "Smart Stay API Running",
            "docs": "/docs",
            "hint": "להרצת האתר: npm run build בתיקיית frontend",
        }
