from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from controllers.AdminController import get_current_admin
from database.dependencies import get_db
from dtos import PlacementDTO, PlacementCreateDTO, PlacementUpdateDTO
from services.mapper.Placements import placement_service

router = APIRouter(prefix="/placements", tags=["Placement"])


# נתיבים קבועים לפני "/{id}".
@router.get("/room/{room_id}", response_model=list[PlacementDTO])
def by_room(room_id: int, admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    return placement_service.get_by_room(db, room_id)


@router.get("/vacation/{vacation_id}", response_model=list[PlacementDTO])
def by_vacation(vacation_id: int, admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    return placement_service.get_by_vacation(db, vacation_id)


@router.get("/available", response_model=list[PlacementDTO])
def available(admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    return placement_service.get_available(db)


@router.get("/", response_model=list[PlacementDTO])
def get_all(admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    return placement_service.get_all(db)


@router.get("/{id:int}", response_model=PlacementDTO)
def get_by_id(id: int, admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    return placement_service.get_by_id(db, id)


@router.post("/", response_model=PlacementDTO)
def create(payload: PlacementCreateDTO, admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    return placement_service.create(db, payload)


@router.put("/{id}", response_model=PlacementDTO)
def update(id: int, payload: PlacementUpdateDTO, admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    return placement_service.update(db, id, payload)


@router.delete("/{id}")
def delete(id: int, admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    return placement_service.delete(db, id)