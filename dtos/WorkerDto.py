from pydantic import BaseModel
from typing import Optional

# עובד מערכת
class WorkerDTO(BaseModel):
    IDCard: int
    Name: Optional[str]
    PhoneNumber: Optional[str]
    Email: Optional[str]
    Permissions: Optional[int]


class WorkerCreateDTO(BaseModel):
    IDCard: Optional[int | str] = None
    Name: str
    PhoneNumber: str
    Email: str
    Permissions: Optional[int] = None


class WorkerUpdateDTO(BaseModel):
    Name: Optional[str] = None
    PhoneNumber: Optional[str] = None
    Email: Optional[str] = None
    Permissions: Optional[int] = None

