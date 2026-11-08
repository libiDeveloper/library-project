from pydantic import BaseModel
from enum import Enum

# סוגי העדפות — חייבים להתאים ל-PreferenceTypeEnum במודל.
# ACCESSIBILITY מוזן גם ע"י migrations/ensure_accessibility_pref.py,
# ובלעדיו קריאת רשימת ההעדפות כולה נכשלת בוולידציה.
class PreferenceTypeEnum(str, Enum):
    SEA_VIEW = "SEA_VIEW"
    LOW_FLOOR = "LOW_FLOOR"
    HIGH_FLOOR = "HIGH_FLOOR"
    ACCESSIBILITY = "ACCESSIBILITY"


class PreferencesDTO(BaseModel):
    PreferencesID: int
    PreferenceType: PreferenceTypeEnum


class PreferencesCreateDTO(BaseModel):
    PreferenceType: PreferenceTypeEnum