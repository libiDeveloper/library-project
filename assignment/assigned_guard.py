"""בקשות שותפות שמעכבות שיבוץ — איתור וביטול, לפני הרצת השיבוץ.

שלב 2 משאיר שיבוץ חלקי בכוונה, ולכן זוג שביקש להיות יחד אך לא ניתן
לשבץ אותו יחד (למשל חדר בלי מקום לשניים, או שותפות שמתנגשת בשותפות אחרת)
עלול להישאר בלי חדר גם כשיש מקום פנוי למשתמשת הבודדת. לפני ההרצה
בודקים כל בקשה בנפרד — האם קיים שיבוץ שבו *שני* הצדדים מקבלים חדר
תחת אילוצי שלב 2. בקשה שאין לה שיבוץ כזה מבוטלת (נמחקת), המשתמשת
מקבלת הסבר בדו"ח, והשיבוץ עצמו ממשיך בלי הבקשה הזו.

הבדיקה דורשת הוכחה שלילית מלאה — אין הגבלת זמן, כדי לא לבטל בקשה
שאפשר לקיים רק בגלל timeout של הסולבר.
"""

from ortools.sat.python import cp_model

from assignment.stage_2_propagation.build_user_domains import build_user_domains
from assignment.stage_2_propagation.constraints_builder import ConstraintsBuilder

FEASIBLE_STATUSES = (cp_model.OPTIMAL, cp_model.FEASIBLE)


def _solver() -> cp_model.CpSolver:
    solver = cp_model.CpSolver()
    solver.parameters.num_search_workers = 8
    return solver


def _request_can_be_kept(context, request) -> bool:
    """האם קיים שיבוץ שבו שני חברות הבקשה מקבלות חדר (יחד, לפי אילוץ השותפות)."""
    u1, u2 = request.UserIDMember1, request.UserIDMember2
    if u1 is None or u2 is None:
        return False

    model = cp_model.CpModel()
    variables = {
        (user.UserID, room.RoomID): model.NewBoolVar(f"p_{user.UserID}_{room.RoomID}")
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
        partner_requests=[request],
    )
    model.Add(assigned_users[u1] == 1)
    model.Add(assigned_users[u2] == 1)

    status = _solver().Solve(model)
    if status in FEASIBLE_STATUSES:
        return True
    if status == cp_model.INFEASIBLE:
        return False
    # מצב לא ידוע — לא מבטלים בקשה בלי הוכחה.
    return True


def cancel_blocking_requests(context) -> dict[int, set[int]]:
    """מבטל בקשות שותפות שאין שיבוץ שמקיים אותן — ומחזיר מי נפגעה."""

    canceled: dict[int, set[int]] = {}
    kept = []

    for request in context.partner_requests:
        if _request_can_be_kept(context, request):
            kept.append(request)
            continue

        u1, u2 = request.UserIDMember1, request.UserIDMember2
        canceled.setdefault(u1, set()).add(u2)
        canceled.setdefault(u2, set()).add(u1)

        if context.session is not None:
            from models import PartnerRequest  # יבוא מקומי — למנוע תלות מעגלית

            context.session.query(PartnerRequest).filter(
                PartnerRequest.PartnerRequestID == request.PartnerRequestID
            ).delete(synchronize_session=False)

    if context.session is not None:
        context.session.commit()

    context.partner_requests = kept
    return canceled
