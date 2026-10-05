from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from controllers.AdminController import get_current_admin
from database.dependencies import get_db
from dtos import VacationersCustomersDTO, VacationersCustomersCreateDTO, VacationersCustomersUpdateDTO
from services.mapper.VacationersCustomers import vc_service# vacationers_customers_service

router = APIRouter(prefix="/vacationers-customers", tags=["VacationersCustomers"])


# נתיבים קבועים חייבים להירשם לפני "/{id}", אחרת "unassigned" נתפס כמזהה.
@router.get("/unassigned", response_model=list[VacationersCustomersDTO])
def get_unassigned(admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    return vc_service.get_unassigned(db)


@router.get("/assigned", response_model=list[VacationersCustomersDTO])
def get_assigned(admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    return vc_service.get_assigned(db)


@router.get("/", response_model=list[VacationersCustomersDTO])
def get_all(admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    return vc_service.get_all(db)


@router.get("/{id:int}", response_model=VacationersCustomersDTO)
def get_by_id(id: int, admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    return vc_service.get_by_id(db, id)


@router.post("/", response_model=VacationersCustomersDTO)
def create(payload: VacationersCustomersCreateDTO, admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    return vc_service.create(db, payload)


@router.put("/{id}", response_model=VacationersCustomersDTO)
def update(id: int, payload: VacationersCustomersUpdateDTO, admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    return vc_service.update(db, id, payload)


@router.get("/{id}/group", response_model=list[VacationersCustomersDTO])
def by_group(id: int, admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    return vc_service.by_group(db, id)


@router.delete("/{id}")
def delete(id: int, admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    return vc_service.delete(db, id)