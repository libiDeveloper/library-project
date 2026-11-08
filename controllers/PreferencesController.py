from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from controllers.AdminController import get_current_admin
from database.dependencies import get_db
from dtos import PreferencesDTO, PreferencesCreateDTO#, PreferencesUpdateDTO
from services.mapper.Preferences import preferences_service

router = APIRouter(prefix="/preferences", tags=["Preferences"])


# נתיבי חיפוש חייבים להירשם לפני "/{id}".
@router.get("/search/{text}", response_model=list[PreferencesDTO])
def search(text: str, admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    return preferences_service.search_preferences(db, text)


@router.get("/type/{type_name}", response_model=list[PreferencesDTO])
def by_type(type_name: str, admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    return preferences_service.get_preferences_by_type(db, type_name)


@router.get("/", response_model=list[PreferencesDTO])
def get_all(admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    return preferences_service.get_all(db)


@router.get("/{id}", response_model=PreferencesDTO)
def get_by_id(id: int, admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    return preferences_service.get_by_id(db, id)


@router.post("/", response_model=PreferencesDTO)
def create(payload: PreferencesCreateDTO, admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    return preferences_service.create(db, payload)


#@router.put("/{id}", response_model=PreferencesDTO)
#def update(id: int, payload: PreferencesUpdateDTO, admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
#    return preferences_service.update(db, id, payload)


@router.delete("/{id}")
def delete(id: int, admin: dict = Depends(get_current_admin), db: Session = Depends(get_db)):
    return preferences_service.delete(db, id)