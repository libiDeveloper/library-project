from services.repository.placement_repository import PlacementRepository

def save_placements(placements, db_session, vacation_id=None):
    repo = PlacementRepository(db_session)

    # שיבוץ קודם של אותו נופש מוחלף — אחרת נרשמת שמשובצת פעמיים
    # מופיעה בשני חדרים, ותוצאה ממקום שבו הזדקקה לשינוי נשארת "תקועה".
    if vacation_id is not None:
        removed = repo.delete_by_vacation_id(vacation_id)
        print("Removed previous placements:", removed)

    for placement in placements:
        print(
            "Saving:",
            placement.RoomID,
            placement.VacationersCustomersID,
            placement.Price,
        )
        repo.create(placement)