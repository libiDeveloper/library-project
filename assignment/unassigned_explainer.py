"""הסבר מדוע משתמשת לא שובצה — לפי המודל עצמו, לא לפי ניחוש.

לכל משתמשת שלא קיבלה חדר, משבצים את *אותה* לחדר ומריצים שוב את אותו
מודל (על עותק נקי) עם אילוץ "היא משובצת". אם אין פתרון — החסימה נובעת
מהמושבים (נרשמו יותר אנשים ממיטות), והפירוט מציג את מקום הרישום שלה.
אם יש פתרון — היעדרותן לא נובע מהקיבולת אלא שיפור שהיה בא על חשבון
משתמשת שמוגנת באילוץ קשיח (למשל שותפות), ומדווחים על כך.

הבדיקות מוגבלות בזמן; אם לא הוכרע בסף הזמן, הסיבה מוצגת כ"לא הוברר".
"""

from ortools.sat.python import cp_model

from assignment.stage_2_propagation.build_user_domains import build_user_domains
from assignment.stage_2_propagation.constraints_builder import ConstraintsBuilder

PROBE_TIME_LIMIT_SECONDS = 60
FEASIBLE_STATUSES = (cp_model.OPTIMAL, cp_model.FEASIBLE)


def _build_plain_model(context):
    """מודל חדש עם אילוצי שלב 2 בלבד (בלי פונקציית מטרה) — לבדיקות 'מה אם'."""
    model = cp_model.CpModel()
    variables = {
        (user.UserID, room.RoomID): model.NewBoolVar(f"u_{user.UserID}_{room.RoomID}")
        for user in context.users
        for room in context.rooms
    }
    assigned_users = {user.UserID: model.NewBoolVar(f"a_{user.UserID}") for user in context.users}
    ConstraintsBuilder().apply(
        model=model,
        variables=variables,
        assigned_users=assigned_users,
        users=context.users,
        rooms=context.rooms,
        room_capacities={room.RoomID: room.NumberOfBeds for room in context.rooms},
        user_constraints=build_user_domains(
            context.users, context.rooms, context.customer_preferences, context.room_preferences
        ),
        partner_requests=context.partner_requests,
    )
    return model, assigned_users


def _solve(model) -> int:
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = PROBE_TIME_LIMIT_SECONDS
    solver.parameters.num_search_workers = 8
    return solver.Solve(model)


def explain_unassigned(context, assignments: dict, names: dict, ids: dict, canceled_partners=None) -> list[dict]:
    """רשימת משתמשות שלא שובצו — עם סיבה מוסברת.

    names: {user_id: name}; ids: {user_id: VacationersCustomers מזהה}.
    """
    total_beds = sum(room.NumberOfBeds or 0 for room in context.rooms)
    total_users = len(context.users)
    explanation = []

    for user in context.users:
        if user.UserID in assignments:
            continue

        model, assigned_users = _build_plain_model(context)
        model.Add(assigned_users[user.UserID] == 1)
        status = _solve(model)

        reason = "capacity"
        if status in FEASIBLE_STATUSES:
            reason = "protected"
        elif status != cp_model.INFEASIBLE:
            reason = "unknown"

        # שותפות שהייתה רשומה בנופש אך בוטלה (אין להן שיבוץ אפשרי יחד)
        canceled = (canceled_partners or {}).get(user.UserID, set())
        partners = [
            names.get(partner_id) or str(partner_id) for partner_id in sorted(canceled)
        ]
        if canceled:
            reason = "partner_unavailable"

        explanation.append(
            {
                "UserID": user.UserID,
                "Name": names.get(user.UserID) or getattr(user, "Name", None),
                "Phone": getattr(user, "Phone", None),
                "VacationersCustomersID": ids.get(user.UserID),
                "reason": reason,
                "total_users": total_users,
                "total_beds": total_beds,
                "partner_names": partners,
            }
        )

    return explanation
