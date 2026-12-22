# Smart Stay - Room Assignment Optimization Engine

## 📋 Overview

Smart Stay is a sophisticated room assignment system for vacation resorts that uses **SAT-CP (SAT-based Constraint Programming)** to optimize room assignments based on guest preferences and constraints.

The system implements a 6-stage optimization pipeline:
1. **Stage 1**: Load data and create CP-SAT variables
2. **Stage 2**: Build domains and apply constraints
3. **Stage 3**: Run CP-SAT solver with MRV heuristic
4. **Stage 4**: Analyze solution and conflicts
5. **Stage 5**: Build optimization objective (maximize satisfaction)
6. **Stage 6**: Extract solution and save placements

---

## 🚀 Quick Start

### Installation

```bash
# Install dependencies
pip install -r requirements.txt

# Create database tables (first run)
python create_tables.py
```

### Running the API

```bash
# Start FastAPI server
uvicorn main:app --reload --port 8000
```

The API will be available at `http://localhost:8000`

### Running the Frontend (development)

```bash
cd frontend
npm install
npm run dev
```

The site will be available at `http://localhost:5173` (Vite proxies `/api` to `http://127.0.0.1:8000`).

### Running Assignment Pipeline

```bash
# Run assignment for a vacation
python assignment/run_assignment.py
```

---

## 📁 Project Structure

```
.
├── assignment/                          # Core assignment engine
│   ├── assignment_engine.py            # Main orchestrator
│   ├── run_assignment.py               # Standalone runner
│   ├── stage_1_variables_domains/      # Load data, create variables
│   ├── stage_2_propagation/            # Build domains, apply constraints
│   ├── stage_3_search/                 # CP-SAT solver execution
│   ├── stage_4_conflict_analysis/      # Analyze solution quality
│   ├── stage_5_optimization/           # Maximize satisfaction scores
│   └── stage_6_solution/               # Extract & save placements
├── bot/                                 # Registration chat flow & LLM integration
├── controllers/                         # FastAPI route handlers
├── models/                              # SQLAlchemy ORM models
├── services/                            # Business logic & repositories
├── database/                            # Database connection & schema setup
├── dtos/                                # Data transfer objects
├── frontend/                            # React + Vite site (Hebrew, RTL)
│   ├── src/                             # Pages, components, API client
│   └── public/                          # Static assets (logo, images)
├── docs/                                # Project book & design documents
├── scripts/                             # Seed data & maintenance tools
├── tests/                               # Additional pytest suites
├── .github/workflows/                   # CI (tests + frontend build)
├── main.py                              # FastAPI app entry point
├── create_tables.py                     # Database initialization
├── requirements.txt                     # Python dependencies
└── pytest.ini                           # Test configuration
```

---

## 📚 Documentation

The full project book and design documents live in [`docs/`](docs/) — including the
functional specification, architecture, data model, algorithm description and user guide.

---

## 🔄 Continuous Integration

Every push and pull request to `main` runs the GitHub Actions workflow in
`.github/workflows/ci.yml`:

- **Backend** — installs `requirements.txt`, creates a fresh SQLite schema and runs `pytest`.
- **Frontend** — runs `npm ci`, `npm run typecheck` and `npm run build`.

---

## 🏗️ Architecture

### Tech Stack
- **Framework**: FastAPI + SQLAlchemy (ORM)
- **Solver**: Google OR-Tools CP-SAT v9.15.6755
- **Database**: SQL Server (via pyodbc) or SQLite
- **Language**: Python 3.10+

### Database Models
- **Vacation**: Group of guests in a hotel
- **User**: Individual guest
- **Room**: Hotel room with preferences
- **Placement**: Final assignment (user → room)
- **Preferences**: User/Room preference tags
- **Group**: Group membership (for constraints)
- **PartnerRequests**: Special room requests

### API Endpoints

#### Assignment Management
- `POST /assignments/run` - Run assignment pipeline
- `GET /assignments/{vacation_id}` - Get placements for vacation

#### CRUD Endpoints
- `/users/`, `/hotels/`, `/rooms/`, `/vacations/`
- `/placements/`, `/preferences/`, `/groups/`, etc.

---

## 🎯 How the Solver Works

### Stage 1: Variables & Domains
```
For each (user, room) pair:
  - Create binary variable x[user_id, room_id]
  - Initialize model with OR-Tools CP-SAT
  - Load vacation data (users, rooms, preferences)
```

### Stage 2: Constraint Propagation
```
Build user domains:
  user_domain[user_i] = {room_j | user_i can be assigned to room_j}

Apply constraints:
  1. Each user assigned exactly 1 room
  2. Room capacity: sum(assignments to room_k) ≤ capacity_k
  3. Domain enforcement: x[user_i, room_j] = 0 for invalid pairs
```

### Stage 3: Search
```
Configure solver:
  - Search workers: 8
  - Timeout: 300 seconds
  - Heuristic: MRV (Most Restricted Variable first)

Execute solver.Solve(model)
```

### Stage 4: Conflict Analysis
```
Extract solver statistics:
  - Branches searched
  - Conflicts encountered
  - Wall time

Detect infeasibility & build report
```

### Stage 5: Optimization
```
Calculate satisfaction scores for each (user, room) assignment
Build objective: Maximize(Σ satisfaction_score * x[user_id, room_id])
```

### Stage 6: Solution
```
Extract assignments from solved model
Build Placement objects
Save to database
Export Excel report
```

---

## 🔧 Configuration

### Environment Variables (optional)
```bash
# SQL Server (if not using SQLite)
DATABASE_URL=mssql+pyodbc://user:password@server/SMART_STAY?driver=ODBC Driver 17 for SQL Server

# Or individual settings:
DB_SERVER=localhost
DB_NAME=SMART_STAY
DB_USER=admin
DB_PASSWORD=password
DB_DRIVER=ODBC Driver 17 for SQL Server
```

If no environment variables are set, the system defaults to SQLite (`smart_stay.db`).

### Environment Variables (required in production)

```bash
# מנהל המערכת — סיסמה חייבת להיות מוגדרת בסביבת הפרודקשן
ADMIN_PASSWORD=<strong-password>

# development (ברירת מחדל) או production
# בפרודקשן אין מקורות dev מורשים ל-CORS
APP_ENV=production

# מקורות מורשים ל-CORS, מופרדים בפסיק (רק כשה-frontend מתארח בדומיין אחר)
# לדוגמה: https://smart-stay.example.com,https://www.smart-stay.example.com
CORS_ALLOW_ORIGINS=
```

### Frontend

ה-frontend (React + Vite) נמצא בתיקיית `frontend`. בזמן פיתוח מריצים
`npm run dev` בתיקיית ה-frontend; השרת מזהה את מקור הפיתוח
(`localhost:5173`) אוטומטית רק כש-`APP_ENV` אינו `production`.
בפריסה מריצים `npm run build`, והשרת מגיש את `frontend/dist` מאותו דומיין —
ואז אין צורך ב-CORS כלל.

הגופנים (Heebo, Frank Ruhl Libre) ארוזים בחבילה (`@fontsource`) ואינם נטענים
מ-Google Fonts — כך האתר נטען כראוי גם בסביבה מסוננת.

האתר הציבורי נשען על נקודות הקצה `GET /api/public/vacations`,
`GET /api/public/ai-status`, `GET /api/public/assistant` (GET/POST) ו-
`POST /api/public/chat/start`, `POST /api/public/chat` (שיחת ההרשמה).

### LLM (Claude)

שיחת ההרשמה והעוזר של האתר עובדים דרך `bot/llm.py` (SDK רשמי `anthropic`):

```bash
# מפתח Claude — בלעדיו המערכת עובדת במצב מילות מפתח, והאתר מציין זאת בשקיפות
ANTHROPIC_API_KEY=<key>
LLM_MODEL_ANTHROPIC=claude-opus-5   # ברירת מחדל
LLM_EFFORT=low                      # low / medium / high
LLM_MAX_TOKENS=4000
LLM_TIMEOUT=60

# אופציונלי: ספק OpenAI-compatible במקום Anthropic
LLM_PROVIDER=openai
LLM_API_KEY=<key>
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=gpt-4o-mini
```

בלי מפתח (`/api/public/ai-status` מחזיר `live: false`) כל התשובות מגיעות
מתבניות מקומיות מדויקות, והמערכת אינה מצהירה שהמודל פעיל.

### Docker

```bash
docker build -t smart-stay .
docker run -d --name smart-stay -p 8000:8000 \
  -e DATABASE_URL="..." \
  -e ADMIN_PASSWORD="..." \
  -e APP_ENV=production \
  -e CORS_ALLOW_ORIGINS="https://smart-stay.example.com" \
  smart-stay
```

התמונה בונה את ה-frontend בשלב נפרד ומריצה את השרת כמשתמש לא-שורש.
השרת רץ עם תהליך אחד (`--workers 1`) מפני שטוקני ההתחברות של המנהל
נשמרים בזיכרון התהליך. טוקני המנהל עדיין נשמרים בזיכרון; שיחות הבוט כבר נשמרות
במסד בטבלת `bot_sessions` (`models/BotSession.py`).

---

## ✅ Testing

```bash
# כל הבדיקות (SQLite זמני)
DATABASE_URL="sqlite:///./_t.db" python create_tables.py
DATABASE_URL="sqlite:///./_t.db" pytest -q

# בדיקות אבטחה — נקודות קצה פנימיות דורשות טוקן מנהל
pytest test_api_security.py -v

# בדיקות שיחה של הבוט
pytest test_bot_inquiries.py tests/test_bot_session_persistence.py -v
```

הבדיקות משתמשות ב-fixture `client` מ-`conftest.py`, שמצרף אוטומטית
טוקן מנהל תקין. בדיקות אנונימיות משתמשות ב-`TestClient(app)` בלי כותרת.

---

## 📝 Example Usage

### Via FastAPI
```bash
curl -X POST http://localhost:8000/assignments/run \
  -H "Content-Type: application/json" \
  -d '{"vacation_id": 1, "hotel_id": 5}'
```

### Via Python Script
```python
from database.connection import SessionLocal
from assignment.assignment_engine import AssignmentEngine

session = SessionLocal()
engine = AssignmentEngine(session)
result = engine.run(vacation_id=1, hotel_id=5)

print(f"Placements created: {len(result['placements'])}")
print(f"Satisfaction score: {result['report'].get('avg_satisfaction')}")
session.close()
```

---

## 🐛 Troubleshooting

### Import Errors
```
ModuleNotFoundError: No module named 'ortools'
→ Run: pip install -r requirements.txt
```

### Database Errors
```
sqlalchemy.exc.OperationalError: Connection refused
→ Check DATABASE_URL environment variable
→ Run: python create_tables.py to initialize
```

### No Vacation Found
```
ValueError: Vacation 1 not found
→ Add test data: INSERT INTO Vacations VALUES (1, 'Test', ...);
```

---

## 📊 Performance

Typical assignment for 100 users → 20 rooms:
- **Stage 1**: ~50ms (data loading)
- **Stage 2**: ~100ms (constraint building)
- **Stage 3**: 1-30s (solver search)
- **Stage 4**: ~10ms (analysis)
- **Stage 5**: ~50ms (objective building)
- **Stage 6**: ~100ms (solution extraction & saving)

**Total**: 1-35 seconds (depends on constraint tightness)

---

## 📚 References

- [Google OR-Tools CP-SAT Documentation](https://developers.google.com/optimization/cp/cp_solver)
- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [SQLAlchemy Documentation](https://docs.sqlalchemy.org/)

---

## 👤 Author

Developed for Smart Stay Vacation Resort System

---

## 📄 License

Proprietary - All rights reserved
