def build_user_domains(users, rooms, customer_prefs, room_prefs):
    """
    מחזיר dict:
        user_id -> רשימת חדרים אפשריים

    כל חדר עם קיבולת בסיסית נחשב אפשרי — ההעדפות *אינן* מסננות חדרים;
    הן מיוצגות בפונקציית המטרה (שלב 5). סינון חדרים לפי העדפה עלול
    להשאיר משתמשת בלי שום חדר כשאין חדר שמתאים להעדפה שלה.
    """
    domains = {}

    for user in users:
        # כל חדר שיש בו לפחות מיטה אחת — ההעדפות הן אופטימיזציה, לא סינון.
        candidate_rooms = [
            room.RoomID for room in rooms if (getattr(room, 'NumberOfBeds', 1) or 0) >= 1
        ]

        domains[user.UserID] = candidate_rooms

    return domains
