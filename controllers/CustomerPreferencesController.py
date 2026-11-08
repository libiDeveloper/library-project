from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from controllers.AdminController import get_current_admin
from database.dependencies import get_db
from dtos import CustomerPreferencesDTO, CustomerPreferencesCreateDTO, CustomerPreferencesUpdateDTO
from services.mapper.CustomerPreferences import cp_service

router = APIRouter(prefix="/customer-preferences", tags=["CustomerPreferences"])


@router.get("/", response_model=list[CustomerPreferencesDTO])
def get_all(admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    return cp_service.get_all(db)


@router.get("/{id}", response_model=CustomerPreferencesDTO)
def get_by_id(id: int, admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    return cp_service.get_by_id(db, id)


@router.post("/", response_model=CustomerPreferencesDTO)
def create(payload: CustomerPreferencesCreateDTO, admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    return cp_service.create(db, payload)


@router.put("/{id}", response_model=CustomerPreferencesDTO)
def update(id: int, payload: CustomerPreferencesUpdateDTO, admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    return cp_service.update(db, id, payload)


@router.delete("/{id}")
def delete(id: int, admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    return cp_service.delete(db, id)