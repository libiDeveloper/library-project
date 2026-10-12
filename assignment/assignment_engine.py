# assignment/assignment_engine.py

from sqlalchemy.orm import Session

from services.repository.vacationers_customers_repository import VacationersCustomersRepository
from services.repository.room_repository import RoomRepository
from models import PreferencePrice, Vacation
from assignment.stage_1_variables_domains.stage_1_service import Stage1VariablesAndDomainsService
from assignment.stage_2_propagation.stage_2_service import Stage2PropagationService
from assignment.stage_3_search.stage_3_service import Stage3SearchService
from assignment.stage_4_conflict_analysis.stage_4_service import Stage4Service
from assignment.stage_4_conflict_analysis.conflict_report_builder import ConflictReportBuilder
from assignment.stage_4_conflict_analysis.solver_statistics import SolverStatistics
from assignment.stage_4_conflict_analysis.infeasibility_detector import InfeasibilityDetector
from assignment.stage_5_optimization.stage_5_service import Stage5OptimizationService
from assignment.stage_5_optimization.satisfaction_score_calculator import SatisfactionScoreCalculator
from assignment.stage_5_optimization.room_score_calculator import RoomScoreCalculator
from assignment.stage_5_optimization.objective_builder import ObjectiveBuilder
from assignment.stage_6_solution.stage_6_service import run_stage_6
from assignment.assigned_guard import cancel_blocking_requests
from assignment.unassigned_explainer import explain_unassigned


def _preference_extra_by_user(context, db: Session) -> dict:
    """תוספת המחיר של ההעדפה של כל משתמשת בנופש: {UserID: תוספת}.

    מודול התמחור (price.price_calculator) אחראי על החישוב; כאן רק קוראים
    לו פעם אחת לכל העדפה כדי לא לשלוף מהמסד לכל משתמשת וחדר בנפרד.
    """
    extra_by_preference: dict[int, float] = {}
    result = {}
    for customer_preference in context.customer_preferences:
        preference_id = customer_preference.PreferencesID
        if preference_id not in extra_by_preference:
            price_item = (
                db.query(PreferencePrice)
                .filter(PreferencePrice.PreferenceID == preference_id)
                .first()
            )
            extra_by_preference[preference_id] = (
                float(price_item.AdditionalPrice) if price_item else 0.0
            )
        result[customer_preference.UserID] = extra_by_preference[preference_id]
    return result


def _build_price_lookup(context, db: Session) -> dict:
    """מחיר לכל צירוף (משתמשת, חדר) עבור השיבוץ.

    המחיר הוא מחיר הבסיס של הנופש ועליו ההעדפה של המשתמשת — כמו
    calculate_individual_price במודול התמחור. משתמשת בלי רשומת
    VacationersCustomers לא מקבלת שיבוץ, ולכן לא מופיעה במפה.

    מוחזר dict שממופה (UserID, RoomID) -> מחיר.
    """
    vacation = context.vacation
    if vacation is None or vacation.BasicCost is None:
        return {}

    base_price = float(vacation.BasicCost)
    extra_by_user = _preference_extra_by_user(context, db)
    vc_user_ids = {vc.UserID for vc in context.vacation_customers}

    price_lookup = {}
    for user in context.users:
        user_id = getattr(user, "UserID", None)
        if user_id is None or user_id not in vc_user_ids:
            continue
        price = base_price + extra_by_user.get(user_id, 0.0)
        # המפתח כולל גם את החדר מפני שזה המפתח שהמודל קורא ממנו בשיבוץ;
        # המחיר של המשתמשת זהה בכל חדר והוא נקבע מראש.
        for room in context.rooms:
            room_id = getattr(room, "RoomID", None)
            if room_id is not None:
                price_lookup[(user_id, room_id)] = price

    return price_lookup


class AssignmentEngine:

    def __init__(self, session: Session):
        self._session = session

    def run(self, vacation_id: int, hotel_id: int = None):
        # ==========================
        # לבחון אם צריך לקבל את hotel_id מתוך הנופש
        # ==========================
        if hotel_id is None:
            vacation = self._session.query(Vacation).filter(Vacation.VacationID == vacation_id).one_or_none()
            if vacation is None:
                raise ValueError(f"Vacation {vacation_id} not found")
            hotel_id = vacation.HotelID

        # ==========================
        # שלב 1 - Stage1
        # ==========================
        stage1 = Stage1VariablesAndDomainsService(
            vacationers_customers_repository=VacationersCustomersRepository(self._session),
            room_repository=RoomRepository(self._session),
            session=self._session
        )

        context = stage1.execute(
            vacation_id,
            hotel_id=hotel_id
        )

        # ==========================
        # ניקוי בקשות שותפות שאין להן שיבוץ אפשרי (לפני המודל)
        # ==========================
        canceled_partners = cancel_blocking_requests(context)

        # ==========================
        # שלב 2 - Stage2
        # ==========================
        stage2 = Stage2PropagationService()
        stage2.execute(context)

        # ==========================
        # שלב 5 - Stage5
        # ==========================
        stage5 = Stage5OptimizationService(
            score_calculator=SatisfactionScoreCalculator(),
            room_score_calculator=RoomScoreCalculator(),
            objective_builder=ObjectiveBuilder()
        )
        stage5.execute(context)

        # ==========================
        # שלב 3 - Stage3
        # ==========================
        stage3 = Stage3SearchService()
        solver, status = stage3.execute(context)

        # ==========================
        # שלב 4 - Stage4
        # ==========================
        stage4 = Stage4Service(
            statistics_builder=SolverStatistics(),
            report_builder=ConflictReportBuilder(),
            infeasibility_detector=InfeasibilityDetector()
        )
        stage4.execute(solver, status)

        # ==========================
        # שלב 6 - Stage6
        # ==========================
        price_lookup = _build_price_lookup(context, self._session)
        total_users = len(context.users)

        result = run_stage_6(
            context.variables,
            solver,
            self._session,
            vacation_id,
            price_lookup,
            total_users,
            context.vacation_customers,
            context
        )

        # הסבר מדוע משתמשות לא שובצו — לפי המודל עצמו
        names = {user.UserID: user.Name for user in context.users}
        ids = {vc.UserID: vc.VacationIDForCustomers for vc in context.vacation_customers}
        result["unassigned"] = explain_unassigned(
            context,
            result["assignments"],
            names=names,
            ids=ids,
            canceled_partners=canceled_partners,
        )
        result["canceled_partners"] = [
            {
                "UserID": user_id,
                "PartnerUserID": partner_id,
                "UserName": names.get(user_id),
                "PartnerName": names.get(partner_id),
            }
            for user_id, partners in canceled_partners.items()
            for partner_id in partners
        ]

        return result