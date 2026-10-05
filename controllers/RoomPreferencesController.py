from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from controllers.AdminController import get_current_admin
from database.dependencies import get_db
from dtos import RoomPreferencesDTO, RoomPreferencesCreateDTO, RoomPreferencesUpdateDTO
from services.mapper.RoomPreferences import rp_service

router = APIRouter(prefix="/room-preferences", tags=["RoomPreferences"])


@router.get("/", response_model=list[RoomPreferencesDTO])
def get_all(admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    return rp_service.get_all(db)


@router.get("/{id}", response_model=RoomPreferencesDTO)
def get_by_id(id: int, admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    return rp_service.get_by_id(db, id)


@router.post("/", response_model=RoomPreferencesDTO)
def create(payload: RoomPreferencesCreateDTO, admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    return rp_service.create(db, payload)


@router.put("/{id}", response_model=RoomPreferencesDTO)
def update(id: int, payload: RoomPreferencesUpdateDTO, admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    return rp_service.update(db, id, payload)


@router.delete("/{id}")
def delete(id: int, admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    return rp_service.delete(db, id)