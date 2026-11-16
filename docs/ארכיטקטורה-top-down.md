# ארכיטקטורה Top-Down

פרק זה מציג את המערכת מלמעלה למטה: מן הצורך של האדם, דרך הממשק, דרך ה-API, עד הלוגיקה, המנוע והמסד. בכל רמה מוצג רק מה שרואה הרמה שמעליה.

## רמה 1 — בעלת המערכת

> "אני רוצה לנהל הרשמה ושיבוץ לנופש, ולקבל דוחות."

היא רואה: אתר, כניסה, לוח, כפתור "הרצת שיבוץ", כפתור "הורדת דוח".

## רמה 2 — המשתמשת והממשק

**המשתמשת הפונקציונלית של המערכת:** נופשת.
**המשתמשת הניהולית:** מזכירה.

הממשק מציע:
- עמוד בית עם תמונות הרעיון (נופש נשים, כשרות, תוכנית).
- "הרשמה" → שיחה.
- "השיבוץ שלי" → כרטיס אישי.
- "ניהול" → לוגין.

## רמה 3 — ה-API

| קבוצת נתיבים | קידומת | דורש טוקן |
|----------------|---------|-------------|
| ציבורי | `/api/public` | לא |
| מנהל | `/api/admin` | כן |
| שיבוץ | `/api/assignments` | כן |
| בריאות | `/api/health` | לא |

21 ה-routers בפועל (כולם תחת `/api`):

| Router | Router |
|--------|--------|
| `admin` | `preferences` |
| `assignments` | `preference-prices` |
| `bot` | `price` |
| `customer-preferences` | `public` |
| `groups` | `rooms` |
| `group-members` | `room-preferences` |
| `hotels` | `users` |
| `hotel-preferences` | `vacations` |
| `partner-requests` | `vacationers-customers` |
| `permissions` | `workers` |
| `placements` | |

## רמה 4 — השירותים (Domain Services)

| שירות עסקי | שאלות שהוא עונה עליהן |
|-------------|--------------------------|
| RegistrationChatService | "מה השאלה הבאה? מה נשמר? האם ניתן לאשר?" |
| PartnerPairing | "מה קורה כשמישהי מבקשת שותפה?" |
| PriceCalculator | "כמה עולה לנופשת זו?" |
| SiteAssistant | "מה התשובה על שאלת הנופשת?" |
| AssignmentEngine | "איך לשבץ את כולן?" |

## רמה 5 — המנוע (Core Algorithms)

```
VacationID ──► Load data ──► Variables x[u,r] ──► cancel_blocking_requests
                                                        │
                                                        ▼
                                     Constraints ──► Objective ──► CP-SAT solve
                                                                      │
                     explain_unassigned ◄── Save & Excel ◄── Analyze ◄┘
```

## רמה 6 — המודל (Data)

| קבוצה | ישויות |
|--------|--------|
| אנשים | `User`, `Worker`, `Group` |
| מבנה הנופש | `Vacation`, `Hotel`, `Room` |
| העדפות | `Preference`, `CustomerPreference`, `RoomPreference`, `HotelPreference`, `PreferencePrice` |
| תהליך | `Placement`, `PartnerRequest`, `PartnerRequestStatus`, `BotSession` |

## רמה 7 — התשתית

- Python 3.x, FastAPI, uvicorn.
- SQLAlchemy 2.0, pyodbc/SQLite.
- OR-Tools.
- Node/npm (build).
- SQL Server LocalDB (פיתוח) / כל DB (מודולרי).

## מיפוי "מה למה" — דוגמה אחת שלוקחת לכולן

"הנופשת רוצה חדר עם נוף לים, ומזכירה רוצה אופטימיזציה."

| רמה | הביטוי |
|------|--------|
| 1. צורך | "שהנופשת תהיה מרוצה" |
| 2. ממשק | צ'יפ "נוף לים" |
| 3. API | `CustomerPreference(Rating=1, PreferencesID=SEA_VIEW)` |
| 4. שירות | שמירת ההעדפה, תמחור תוספת |
| 5. מנוע | $S(u,r) += 10^6$ עבור חדר עם תג SEA_VIEW |
| 6. מודל | `customer_preferences`, `room_preferences` |
| 7. תשתית | טבלאות SQL |

## עיקרון ה-"Contract"

כל רמה מצהירה על חוזה:
- **רמה 2 → 3:** JSON.
- **רמה 3 → 4:** אובייקטי DTO.
- **רמה 4 → 5:** `AssignmentContext`.
- **רמה 5 → 6:** ORM.
- **רמה 6 → 7:** SQL.

כך אפשר להחליף כל רמה בנפרד, ולבדוק כל שכבה בנפרד.

## סיכום

הארכיטקטורה Top-Down מציגה שהמערכת אינה "אוסף קוד", אלא **שרשרת החלטות**: כל רמה מתרגמת החלטה של הרמה שמעליה לשפה שהרמה שמתחתיה מבינה. היכולת הזו — תרגום נכון בין רמות — היא מה שמייחד מערכת מהודקת ממערכת גדולה.
