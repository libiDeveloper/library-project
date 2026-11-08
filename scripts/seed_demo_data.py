"""הכנת נתוני הדגמה לצפייה באתר.

מריץ על מסד ריק: יוצר מלון כשר, חדרים, נופש, העדפות עם מחיר,
ומשתמשות רשומות. אין שום נתונים אמיתיים — הכול דמה.

שימוש (Windows):
    DATABASE_URL="sqlite:///./_demo.db" python scripts/seed_demo_data.py
"""

import os
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.base import Base  # noqa: E402
from database.connection import SessionLocal, engine  # noqa: E402
from database.ensure_schema import ensure_columns  # noqa: E402
from models import (  # noqa: E402
    CustomerPreferences,
    Hotel,
    HotelPreferences,
    Preferences,
    PreferenceTypeEnum,
    Room,
    User,
    Vacation,
    VacationersCustomers,
)


def seed():
    Base.metadata.create_all(engine)
    ensure_columns(engine)
    db = SessionLocal()
    try:
        if db.query(Hotel).first():
            print("המסד כבר מכיל נתונים — מדלגים על ההזנה.")
            return

        hotel = Hotel(
            Name="מלון אורות הים",
            Address="רחוב הים 1, טבריה",
            Kosher=True,
            ContactPerson="רבקה לוי",
        )
        db.add(hotel)
        db.flush()

        rooms = []
        for floor in (1, 2):
            for number in (1, 2, 3):
                room = Room(
                    RoomNumber=f"{floor}0{number}",
                    Floor=floor,
                    HotelID=hotel.HotelID,
                    NumberOfBeds=3 if floor == 1 else 4,
                )
                db.add(room)
                rooms.append(room)
        db.flush()

        upcoming = Vacation(
            HotelID=hotel.HotelID,
            StartV=date.today() + timedelta(days=30),
            EndV=date.today() + timedelta(days=34),
            Program="נופש משפחות צוות הוראה",
            BasicCost=1200.0,
            NumberOfRooms=len(rooms),
            NumberOfFloors=2,
        )
        past = Vacation(
            HotelID=hotel.HotelID,
            StartV=date.today() - timedelta(days=120),
            EndV=date.today() - timedelta(days=116),
            Program="נופש חגי תשרי",
            BasicCost=1100.0,
            NumberOfRooms=len(rooms),
            NumberOfFloors=2,
        )
        upcoming.IsPublished = True
        db.add_all([upcoming, past])
        db.flush()

        preferences = []
        for pref_type, price in (
            (PreferenceTypeEnum.SEA_VIEW, 120.0),
            (PreferenceTypeEnum.LOW_FLOOR, 0.0),
            (PreferenceTypeEnum.HIGH_FLOOR, 0.0),
            (PreferenceTypeEnum.ACCESSIBILITY, 60.0),
        ):
            pref = Preferences(PreferenceType=pref_type)
            db.add(pref)
            db.flush()
            db.add(HotelPreferences(HotelID=hotel.HotelID, PreferenceID=pref.PreferencesID, Price=price))
            preferences.append(pref)

        names = [
            "שרה כהן", "רחל פרידמן", "לאה וייס", "מרים גולדברג",
            "אסתר שטרן", "דבורה רוזן", "חנה לנדאו", "יהודית ברק",
        ]
        for index, name in enumerate(names, start=1):
            user = User(
                Name=name,
                Phone=f"05000000{index:02d}",
                Email=f"user{index}@example.com",
            )
            db.add(user)
            db.flush()

            db.add(
                VacationersCustomers(
                    UserID=user.UserID,
                    VacationID=upcoming.VacationID,
                    UpdateDate=date.today(),
                )
            )
            db.add(
                CustomerPreferences(
                    Rating=5 - (index % 3),
                    UserID=user.UserID,
                    PreferencesID=preferences[index % len(preferences)].PreferencesID,
                    VacationID=upcoming.VacationID,
                )
            )

        db.commit()
        print(
            f"הוזן: מלון '{hotel.Name}', {len(rooms)} חדרים, "
            f"2 נופשים, {len(names)} משתמשות."
        )
    finally:
        db.close()


if __name__ == "__main__":
    seed()
