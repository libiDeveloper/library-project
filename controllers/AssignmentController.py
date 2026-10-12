import logging
import os

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from database.dependencies import get_db
from assignment.assignment_engine import AssignmentEngine
from controllers.AdminController import get_current_admin
from models import Room, User, VacationersCustomers
from services.mapper.Placements import placement_service

# תיקיית קבצי ה-Excel שמנוע השיבוץ מייצר (excels/ בשורש הפרויקט).
EXCELS_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "excels")
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/assignments", tags=["Assignments"])


@router.post("/run")
def run_assignment(payload: dict, admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    """הפעלת מנוע השיבוץ עבור `vacation_id` (אופציונלי `hotel_id`).

    לא חושפים פרטי שגיאה פנימיים ללקוח — הם נרשמים ביומן השרת בלבד.
    """
    vacation_id = payload.get("vacation_id")
    hotel_id = payload.get("hotel_id")

    if vacation_id is None:
        raise HTTPException(status_code=400, detail="vacation_id is required")

    try:
        engine = AssignmentEngine(db)
        return engine.run(vacation_id=vacation_id, hotel_id=hotel_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception:
        logger.exception("Assignment run failed for vacation %s", vacation_id)
        raise HTTPException(status_code=500, detail="הרצת השיבוץ נכשלה. נסו שוב; אם הבעיה נמשכת בדקו את יומן השרת.")


@router.get("/{vacation_id}")
def get_assignment(vacation_id: int, admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    """החזרת רשימת השיבוצים השמורים עבור `vacation_id` (קריאה בלבד).

    כל שיבוץ נושא את שם הנופשת ופרטי החדר שלה — כדי שאפשר לראות בכל
    מיטה מי יושבת בה, בלי לחבר נתונים בצד הלקוח.
    """
    placements = placement_service.get_by_vacation(db, vacation_id)

    customer_ids = {p.VacationersCustomersID for p in placements}
    names = {}
    if customer_ids:
        rows = (
            db.query(VacationersCustomers.VacationIDForCustomers, User.Name, User.Phone)
            .join(User, User.UserID == VacationersCustomers.UserID)
            .filter(VacationersCustomers.VacationIDForCustomers.in_(customer_ids))
            .all()
        )
        names = {
            vacationers_customers_id: {"name": name, "phone": phone}
            for vacationers_customers_id, name, phone in rows
        }

    room_ids = {p.RoomID for p in placements}
    rooms = {}
    if room_ids:
        rooms = {
            room.RoomID: room
            for room in db.query(Room).filter(Room.RoomID.in_(room_ids)).all()
        }

    result = []
    for placement in placements:
        person = names.get(placement.VacationersCustomersID) or {}
        room = rooms.get(placement.RoomID)
        result.append(
            {
                "PlacementID": placement.PlacementID,
                "RoomID": placement.RoomID,
                "VacationersCustomersID": placement.VacationersCustomersID,
                "Price": float(placement.Price) if placement.Price is not None else None,
                "Name": person.get("name"),
                "Phone": person.get("phone"),
                "RoomNumber": room.RoomNumber if room else None,
                "Floor": room.Floor if room else None,
            }
        )
    return {"placements": result}


@router.get("/files/{filename}")
def download_report(filename: str, admin: dict = Depends(get_current_admin)):
    """הורדת קובץ Excel שנוצר על ידי השיבוץ.

    מורידים רק קבצי .xlsx מתוך תיקיית ה-excels, כדי שלא ניתן יהיה
    להשתמש בנתיב הזה לקריאת קבצים אחרים במחשב.
    """
    if not filename.endswith(".xlsx") or os.path.basename(filename) != filename:
        raise HTTPException(status_code=400, detail="קובץ לא תקין")

    path = os.path.abspath(os.path.join(EXCELS_DIR, filename))
    if os.path.dirname(path) != EXCELS_DIR or not os.path.isfile(path):
        raise HTTPException(status_code=404, detail="הקובץ לא נמצא")

    return FileResponse(
        path,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename=filename,
    )
