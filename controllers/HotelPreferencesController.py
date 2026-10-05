from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from controllers.AdminController import get_current_admin
from database.dependencies import get_db
from dtos import HotelPreferencesDTO, HotelPreferencesCreateDTO, HotelPreferencesUpdateDTO
from services.mapper.HotelPreferences import hp_service

router = APIRouter(prefix="/hotel-preferences", tags=["HotelPreferences"])


@router.get("/", response_model=list[HotelPreferencesDTO])
def get_all(admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    return hp_service.get_all(db)


@router.get("/{id}", response_model=HotelPreferencesDTO)
def get_by_id(id: int, admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    return hp_service.get_by_id(db, id)


@router.post("/", response_model=HotelPreferencesDTO)
def create(payload: HotelPreferencesCreateDTO, admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    return hp_service.create(db, payload)


@router.put("/{id}", response_model=HotelPreferencesDTO)
def update(id: int, payload: HotelPreferencesUpdateDTO, admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    return hp_service.update(db, id, payload)


@router.delete("/{id}")
def delete(id: int, admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    return hp_service.delete(db, id)