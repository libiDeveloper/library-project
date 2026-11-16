from fastapi import HTTPException
from sqlalchemy.orm import Session

from models import Worker
from services.repository.worker_repository import WorkerRepository


class WorkerService:
    def get_all(self, db: Session):
        return WorkerRepository(db).get_all()

    def get_by_id(self, db: Session, worker_id: int):
        item = WorkerRepository(db).get_by_id(worker_id)
        if not item:
            raise HTTPException(status_code=404, detail="Worker not found")
        return item

    def get_by_email(self, db: Session, email: str):
        item = WorkerRepository(db).get_by_email(email)
        if not item:
            raise HTTPException(status_code=404, detail="Worker not found")
        return item

    def get_by_phone(self, db: Session, phone: str):
        item = WorkerRepository(db).get_by_phone(phone)
        if not item:
            raise HTTPException(status_code=404, detail="Worker not found")
        return item

    def get_active(self, db: Session):
        """כל העובדים הפעילים — כרגע כל מי שיש לו הרשאה מוגדרת במודל."""
        return WorkerRepository(db).get_active()

    def by_authorization(self, db: Session, auth_id: int):
        return WorkerRepository(db).get_by_authorization(auth_id)

    @staticmethod
    def _parse_id_card(value, present: bool) -> int | None:
        """תעודת זהות מהטופס: ריקה = מזהה פנימי, טקסט = חייב להיות 5–9 ספרות."""
        if not present:
            return None
        if isinstance(value, int):
            id_card = value
        else:
            text = "".join(ch for ch in str(value or "") if ch.isdigit())
            if not text:
                return None
            id_card = int(text)
        if not 5 <= len(str(id_card)) <= 9:
            raise HTTPException(status_code=400, detail="תעודת זהות חייבת להכיל 5–9 ספרות")
        return id_card

    def create(self, db: Session, payload):
        repo = WorkerRepository(db)
        id_card = self._parse_id_card(
            getattr(payload, "IDCard", None), "IDCard" in payload.model_fields_set
        )
        if id_card is not None:
            # תעודת זהות היא המפתח — כרטיס קיים יעודכן דרך מסלול העריכה.
            if repo.get_by_id(id_card):
                raise HTTPException(status_code=409, detail="Worker already exists")
        else:
            # בלי תעודת זהות: מזהה פנימי שהמשתמש לא רואה, הבא אחרי המקסימלי.
            highest = max((worker.IDCard or 0 for worker in repo.get_all()), default=0)
            id_card = highest + 1
        item = Worker(
            IDCard=id_card,
            Name=payload.Name,
            PhoneNumber=payload.PhoneNumber,
            Email=payload.Email,
            Permissions=payload.Permissions,
        )
        return repo.create(item)

    def update(self, db: Session, worker_id: int, payload):
        repo = WorkerRepository(db)
        item = repo.get_by_id(worker_id)
        if not item:
            raise HTTPException(status_code=404, detail="Worker not found")
        if payload.Name is not None:
            item.Name = payload.Name
        if payload.PhoneNumber is not None:
            item.PhoneNumber = payload.PhoneNumber
        if payload.Email is not None:
            item.Email = payload.Email
        if payload.Permissions is not None:
            item.Permissions = payload.Permissions
        return repo.update(item)

    def delete(self, db: Session, worker_id: int):
        repo = WorkerRepository(db)
        item = repo.get_by_id(worker_id)
        if not item:
            raise HTTPException(status_code=404, detail="Worker not found")
        repo.delete(item)
        return {"deleted": True}


worker_service = WorkerService()
