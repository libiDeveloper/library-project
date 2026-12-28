# -*- coding: utf-8 -*-
"""Generates SVG diagrams for the Smart Stay project book into docs/images/."""
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "images")
os.makedirs(OUT, exist_ok=True)

STYLE = """
  text{font-family:'Segoe UI','Arial Hebrew',Arial,sans-serif; fill:#1c2530}
  .t{font-size:13px; font-weight:600; text-anchor:middle}
  .s{font-size:10.5px; fill:#4a5866; text-anchor:middle}
  .l{font-size:9.5px; fill:#4a5866}
  .box{fill:#fff; stroke:#1f6f6b; stroke-width:1.5}
  .soft{fill:#eaf4f3; stroke:#1f6f6b; stroke-width:1.2}
  .warm{fill:#fff7e6; stroke:#e0b44a; stroke-width:1.2}
  .grey{fill:#f1f4f6; stroke:#d9e0e7; stroke-width:1}
  .dash{fill:#fff; stroke:#4a5866; stroke-dasharray:4 3}
  .ar{stroke:#4a5866; stroke-width:1.6; fill:none; marker-end:url(#ar)}
  .ard{stroke:#4a5866; stroke-width:1.4; fill:none; stroke-dasharray:4 3; marker-end:url(#ar)}
  .bg{fill:#fbfcfd; stroke:#d9e0e7}
"""


def svg(w, h, body):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">\n'
        '  <defs>\n'
        '    <marker id="ar" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">\n'
        '      <path d="M0,0 L10,5 L0,10 z" fill="#4a5866"/>\n'
        '    </marker>\n'
        '  </defs>\n'
        f'  <style>{STYLE}</style>\n'
        f'  <rect x="6" y="6" width="{w - 12}" height="{h - 12}" rx="10" class="bg"/>\n'
        f'  {body}\n'
        '</svg>\n'
    )


def box(x, y, w, h, title, lines=(), cls="box", tcls="t", rx=8):
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" class="{cls}"/>']
    cx = x + w / 2
    if lines:
        out.append(f'<text x="{cx}" y="{y + 22}" class="{tcls}">{title}</text>')
        for i, ln in enumerate(lines):
            out.append(f'<text x="{cx}" y="{y + 40 + i * 15}" class="s">{ln}</text>')
    else:
        out.append(f'<text x="{cx}" y="{y + h / 2 + 4}" class="{tcls}">{title}</text>')
    return "\n".join(out)


def arrow(x1, y1, x2, y2, cls="ar"):
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" class="{cls}"/>'


def label(x, y, text, anchor="middle", size=None):
    st = f' style="font-size:{size}px"' if size else ""
    return f'<text x="{x}" y="{y}" class="l" text-anchor="{anchor}"{st}>{text}</text>'


def save(name, content):
    p = os.path.join(OUT, name)
    with open(p, "w", encoding="utf-8") as f:
        f.write(content)
    print("wrote", name)


# ---------------------------------------------------------------- 1. architecture
b = []
b.append('<text x="360" y="30" class="t" style="font-size:15px">ארכיטקטורה כללית — מונולית מודולרי (FastAPI)</text>')
b.append(box(30, 90, 130, 96, "נופשת", ["דפדפן · אתר", "שיחה • שיבוץ שלי"], "soft"))
b.append(box(30, 230, 130, 70, "מזכירות", ["מסכי ניהול"], "soft"))
b.append(box(200, 70, 170, 260, "React + TypeScript", ["Vite · React Router"], "box"))
for i, t in enumerate(["lib/api.ts (fetch)", "דפי ציבור / ניהול", "Assistant.tsx", "lib/types.ts"]):
    b.append(f'<rect x="212" y="{100 + i * 52}" width="146" height="30" rx="4" class="grey"/>'
             f'<text x="285" y="{120 + i * 52}" class="s" style="fill:#1c2530">{t}</text>')
b.append(box(410, 50, 300, 330, "FastAPI · /api", [], "box"))
b.append('<text x="560" y="72" class="s">21 routers · prefix /api</text>')
rows = [("Controllers", "21 routers · Pydantic DTO"),
        ("Services / Mappers", "valid. · לוגיקה עסקית"),
        ("Repositories", "SQLAlchemy 2.0 ORM")]
for i, (t, s) in enumerate(rows):
    y = 86 + i * 44
    b.append(f'<rect x="424" y="{y}" width="272" height="34" rx="4" class="soft"/>'
             f'<text x="560" y="{y + 14}" class="t" style="font-size:11px">{t}</text>'
             f'<text x="560" y="{y + 28}" class="s" style="font-size:9.5px">{s}</text>')
b.append('<rect x="424" y="222" width="132" height="70" rx="4" class="warm"/>'
         '<text x="490" y="244" class="t" style="font-size:11px">assignment/</text>'
         '<text x="490" y="260" class="s" style="font-size:9.5px">CP-SAT · 6 שלבים</text>'
         '<text x="490" y="276" class="s" style="font-size:9.5px">OR-Tools 9.15</text>')
b.append('<rect x="564" y="222" width="132" height="70" rx="4" class="warm"/>'
         '<text x="630" y="244" class="t" style="font-size:11px">bot/ · services/</text>'
         '<text x="630" y="260" class="s" style="font-size:9.5px">Claude · price/</text>'
         '<text x="630" y="276" class="s" style="font-size:9.5px">שותפות · עוזר</text>')
b.append('<rect x="424" y="304" width="272" height="62" rx="4" class="grey"/>'
         '<text x="560" y="328" class="t" style="font-size:11px">SQLAlchemy 2.0 ORM</text>'
         '<text x="560" y="346" class="s" style="font-size:9.5px">SQL Server LocalDB · SQLite</text>')
b.append(box(200, 360, 170, 56, "Anthropic API", ["Claude · אופציונלי"], "dash"))
b.append(arrow(160, 138, 198, 138))
b.append(arrow(160, 265, 198, 220))
b.append(arrow(370, 200, 408, 200))
b.append(label(389, 192, "HTTPS / JSON", size=8))
b.append(label(389, 214, "REST", size=8))
b.append(arrow(560, 366, 560, 380, "ard"))
b.append(arrow(424, 150, 372, 370, "ard"))
b.append(label(392, 300, "LLM", size=8))
save("diagram-architecture.svg", svg(740, 440, "\n".join(b)))

# ---------------------------------------------------------------- 2. six-stage pipeline
b = []
b.append('<text x="360" y="28" class="t" style="font-size:15px">מנוע השיבוץ — ששת השלבים (AssignmentEngine.run)</text>')
stages = [
    ("1 · טעינה ומשתנים", ["load_vacation_data", "variables_builder", "x[u,r] · a[u]", "assigned_guard"]),
    ("2 · אילוצים", ["ConstraintsBuilder", "C1–C5", "תחום מותר לחדר", "domain"]),
    ("3 · חיפוש", ["SearchEngine", "CP-SAT · MRV", "8 workers", "max 300s"]),
    ("4 · ניתוח", ["Stage4Service", "statistics", "InfeasibilityDetector", "ConflictReport"]),
    ("5 · אופטימיזציה", ["Stage5Service", "RoomScoreCalculator", "SatisfactionScore", "ObjectiveBuilder"]),
    ("6 · פתרון", ["Stage6Service", "extract_solution", "save (idempotent)", "export_to_excel"]),
]
for i, (t, lines) in enumerate(stages):
    x = 30 + i * 118
    b.append(box(x, 60, 104, 150, t, lines, "soft" if i % 2 == 0 else "box"))
    if i < 5:
        b.append(arrow(x + 104, 135, x + 116, 135))
b.append('<rect x="30" y="250" width="690" height="70" rx="8" class="warm"/>')
b.append('<text x="375" y="274" class="t" style="font-size:12px">UnassignedExplainer.explain_unassigned</text>')
b.append('<text x="375" y="292" class="s">בדיקה חוזרת של המודל לכל נופשת שלא שובצה — קוד סיבה: capacity / protected / partner_unavailable / unknown</text>')
b.append('<text x="375" y="308" class="s">5 דוחות Excel: assignments · empty_rooms · free_beds · missing_women · low_score_women</text>')
b.append(arrow(560, 210, 560, 248, "ard"))
save("diagram-pipeline.svg", svg(750, 340, "\n".join(b)))

# ---------------------------------------------------------------- 3. ERD (18 tables)
b = []
b.append('<text x="420" y="28" class="t" style="font-size:15px">תרשים ישויות-קשרים — 18 טבלאות (ERD)</text>')


def ent(x, y, w, title, fields, cls="box"):
    h = 26 + 14 * len(fields) + 8
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" class="{cls}"/>']
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="22" rx="6" fill="#eaf4f3" stroke="#1f6f6b" stroke-width="1"/>')
    out.append(f'<text x="{x + w / 2}" y="{y + 15}" class="t" style="font-size:11px">{title}</text>')
    for i, f in enumerate(fields):
        out.append(f'<text x="{x + 8}" y="{y + 38 + i * 14}" class="l" style="font-size:9px">{f}</text>')
    return "\n".join(out)


b.append(ent(560, 50, 180, "users", ["PK UserID", "Name · Phone (UQ)", "Email (UQ) · Credit"]))
b.append(ent(560, 160, 180, "vacationers_customers", ["PK VacationIDForCustomers", "FK UserID · FK VacationID", "UpdateDate · GroupMemberNumber"]))
b.append(ent(560, 280, 180, "placements", ["PK PlacementID", "FK RoomID", "FK VacationersCustomersID", "Price"]))
b.append(ent(560, 390, 180, "partner_requests", ["PK PartnerRequestID", "FK UserIDMember1", "FK UserIDMember2 · FK VacationID"]))
b.append(ent(560, 490, 180, "partner_request_statuses", ["PK StatusID", "Status · PartnerPhone", "PartnerUserID · ReciprocalRequestID", "LastReminderAt · CreatedAt · UpdatedAt"]))
b.append(ent(320, 50, 180, "vacations", ["PK VacationID", "FK HotelID", "StartV · EndV · Program", "BasicCost · NumberOfRooms", "NumberOfFloors · IsPublished"]))
b.append(ent(320, 230, 180, "hotels", ["PK HotelID", "Name · Address", "Kosher · ContactPerson"]))
b.append(ent(320, 330, 180, "rooms", ["PK RoomID", "RoomNumber · Floor", "FK HotelID", "NumberOfBeds"]))
b.append(ent(320, 450, 180, "hotel_preferences", ["PK HotelPreferencesID", "FK HotelID · FK PreferencesID", "Price"]))
b.append(ent(80, 50, 180, "preferences", ["PK PreferencesID", "PreferenceType (Enum)"]))
b.append(ent(80, 150, 180, "customer_preferences", ["PK CustomerPreferencesID", "Rating (1–5)", "FK UserID · FK PreferencesID", "FK VacationID"]))
b.append(ent(80, 280, 180, "room_preferences", ["PK RoomPreferencesID", "FK RoomID · FK PreferencesID"]))
b.append(ent(80, 370, 180, "preference_prices", ["PK PreferencePriceID", "FK PreferencesID", "AdditionalPrice"]))
b.append(ent(80, 470, 180, "groups", ["PK GroupID", "FK UserID · GroupName", "NumberofParticipants", "FK VacationID · GroupPrice", "IndividualPrice · PaidAsAGroup"]))
b.append(ent(80, 600, 180, "group_members", ["PK IDOfGroupMembers", "FK GroupID · Telephone"]))
b.append(ent(320, 560, 180, "workers", ["PK IDCard", "Name · PhoneNumber · Email", "FK Permissions"]))
b.append(ent(320, 660, 180, "permissions", ["PK AuthorizationID", "AuthorizationType"]))
b.append(ent(560, 620, 180, "bot_sessions", ["PK SessionID", "UserID · VacationID · GroupID (רך)", "Phone · Status · CurrentQuestionID", "AnswersJSON · CreatedAt · UpdatedAt"]))
rels = [
    (650, 112, 650, 160, "1:N"),
    (650, 222, 650, 280, "1:N"),
    (650, 342, 650, 390, "1:N"),
    (650, 452, 650, 490, "1:N"),
    (560, 190, 500, 190, "N:1"),
    (560, 300, 500, 300, "N:1"),
    (560, 320, 500, 360, "N:1"),
    (410, 120, 410, 230, "N:1"),
    (410, 300, 410, 330, "1:N"),
    (320, 380, 260, 380, "N:1"),
    (320, 480, 260, 480, "N:1"),
    (320, 180, 260, 180, "1:N"),
    (260, 230, 320, 260, "N:1"),
    (170, 112, 170, 150, "1:N"),
    (260, 170, 320, 170, "N:1"),
    (170, 200, 170, 280, "1:N"),
    (170, 330, 170, 370, "N:1"),
    (170, 520, 170, 600, "1:N"),
    (410, 610, 410, 660, "N:1"),
    (560, 650, 500, 650, "—"),
]
for x1, y1, x2, y2, t in rels:
    b.append(arrow(x1, y1, x2, y2, "ard"))
    b.append(label((x1 + x2) / 2 + 10, (y1 + y2) / 2 - 3, t, size=8))
save("diagram-erd.svg", svg(840, 740, "\n".join(b)))

# ---------------------------------------------------------------- 4. class diagram (engine)
b = []
b.append('<text x="400" y="28" class="t" style="font-size:15px">דיאגרמת מחלקות — מנוע השיבוץ (AssignmentEngine)</text>')
b.append(box(290, 50, 220, 50, "AssignmentEngine", ["run(vacation_id) → AssignmentResult"], "soft"))
names = [
    ("Stage1 · Variables", ["load_vacation_data", "variables_builder", "assigned_guard"]),
    ("Stage2 · Constraints", ["ConstraintsBuilder.apply", "C1..C5"]),
    ("Stage3 · Search", ["SearchEngine.search", "SearchStrategyBuilder", "SolverConfiguration"]),
    ("Stage4 · Analysis", ["Stage4Service.execute", "ConflictReportBuilder", "InfeasibilityDetector"]),
    ("Stage5 · Objective", ["Stage5OptimizationService", "RoomScoreCalculator", "SatisfactionScoreCalculator", "ObjectiveBuilder"]),
    ("Stage6 · Solution", ["run_stage_6", "extract_solution", "PlacementBuilder", "PlacementSaver", "ExcelExporter"]),
]
for i, (t, lines) in enumerate(names):
    col = i % 3
    row = i // 3
    x = 40 + col * 250
    y = 140 + row * 130
    b.append(box(x, y, 220, 100, t, lines, "box"))
    if row == 0:
        b.append(arrow(400, 100, x + 110, y - 2, "ard"))
    else:
        b.append(arrow(x + 110, y - 2, x + 110, y - 30, "ard"))
b.append(box(290, 400, 220, 50, "UnassignedExplainer", ["explain_unassigned(...)"], "warm"))
b.append(box(40, 400, 220, 50, "AssignmentContext", ["נופש · מלון · חדרים · נרשמות"], "warm"))
b.append(box(540, 400, 220, 50, "AssignmentResult", ["placements · report · explanations"], "warm"))
b.append(arrow(290, 425, 262, 425, "ard"))
b.append(arrow(510, 425, 538, 425, "ard"))
save("diagram-classes.svg", svg(800, 470, "\n".join(b)))

# ---------------------------------------------------------------- 5. screen flow (navigation)
b = []
b.append('<text x="420" y="28" class="t" style="font-size:15px">מפת ניווט בין המסכים (React Router)</text>')
b.append(box(330, 50, 180, 44, "Layout · PublicLayout", ["כותרת · ניווט · עוזר צף"], "grey"))
b.append(box(40, 130, 160, 50, "Home  /", ["אתר ציבורי"], "soft"))
b.append(box(230, 130, 160, 50, "Register  /register", ["שיחת הרשמה"], "soft"))
b.append(box(420, 130, 160, 50, "MyPlacement", ["/my-placement"], "soft"))
b.append(box(610, 130, 160, 50, "NotFound  *", ["404"], "grey"))
b.append(box(330, 250, 180, 50, "Login  /admin/login", ["סיסמת מנהל"], "warm"))
b.append(box(330, 340, 180, 44, "RequireAdmin", ["טוקן ב-localStorage"], "grey"))
b.append(box(40, 430, 150, 44, "Dashboard", ["/admin"], "box"))
b.append(box(200, 430, 150, 44, "Vacations", ["/admin/vacations"], "box"))
b.append(box(360, 430, 150, 44, "Hotels", ["/admin/hotels"], "box"))
b.append(box(520, 430, 150, 44, "Secretaries", ["/admin/secretaries"], "box"))
b.append(box(40, 520, 150, 44, "Users", ["/admin/users"], "box"))
b.append(box(200, 520, 150, 44, "Assignment", ["/admin/assignment"], "box"))
for x in (120, 310, 500):
    b.append(arrow(x, 94, x, 128, "ard"))
b.append(arrow(330, 180, 400, 248, "ard"))
b.append(label(330, 225, "כניסת מזכירות", anchor="end", size=8))
b.append(arrow(420, 300, 420, 338, "ard"))
b.append(arrow(420, 384, 420, 410, "ard"))
b.append('<line x1="60" y1="410" x2="640" y2="410" class="ard"/>')
for x in (115, 275, 435, 595):
    b.append(arrow(x, 410, x, 428, "ard"))
b.append(arrow(115, 474, 115, 518, "ard"))
b.append(arrow(275, 474, 275, 518, "ard"))
save("diagram-screens.svg", svg(820, 590, "\n".join(b)))

# ---------------------------------------------------------------- 6. use cases
b = []
b.append('<text x="420" y="28" class="t" style="font-size:15px">תרשים תרחישי שימוש (Use Cases)</text>')
b.append('<rect x="170" y="50" width="480" height="330" rx="10" class="bg"/>')
b.append('<text x="410" y="72" class="t" style="font-size:12px">Smart Stay</text>')
ucs = [
    ("UC1 · הרשמה לנופש (שיחה)", 110, 190),
    ("UC2 · נופשת חוזרת", 240, 190),
    ("UC3 · בקשת שותפה", 370, 190),
    ("UC4 · השיבוץ שלי", 500, 190),
    ("UC5 · שאלה לעוזר", 110, 300),
    ("UC6 · ניהול נופש", 240, 300),
    ("UC7 · ניהול מלון וחדרים", 370, 300),
    ("UC8 · ניהול עובדות והרשאות", 500, 300),
    ("UC9 · הרצת שיבוץ", 240, 400),
    ("UC10 · הורדת דוח", 370, 400),
    ("UC11 · ניתוח אי-שיבוצים", 500, 400),
]
for t, x, y in ucs:
    b.append(f'<ellipse cx="{x}" cy="{y}" rx="62" ry="26" fill="#eaf4f3" stroke="#1f6f6b" stroke-width="1.2"/>')
    b.append(f'<text x="{x}" y="{y + 4}" class="s" style="fill:#1c2530; font-size:9.5px">{t}</text>')


def actor(x, y, name, sub=None):
    out = [f'<circle cx="{x}" cy="{y}" r="12" class="box"/>',
           f'<line x1="{x}" y1="{y + 12}" x2="{x}" y2="{y + 40}" class="ar"/>',
           f'<line x1="{x - 15}" y1="{y + 22}" x2="{x + 15}" y2="{y + 22}" class="ar"/>',
           f'<line x1="{x}" y1="{y + 40}" x2="{x - 12}" y2="{y + 60}" class="ar"/>',
           f'<line x1="{x}" y1="{y + 40}" x2="{x + 12}" y2="{y + 60}" class="ar"/>',
           f'<text x="{x}" y="{y + 78}" class="s" style="font-size:10px">{name}</text>']
    if sub:
        out.append(f'<text x="{x}" y="{y + 92}" class="s" style="font-size:9px">{sub}</text>')
    return "\n".join(out)


b.append(actor(60, 150, "נופשת"))
b.append(actor(60, 330, "מזכירות"))
b.append(actor(760, 150, "מנוע שיבוץ", "(CP-SAT)"))
b.append(actor(760, 330, "Claude API", "(אופציונלי)"))
for x, y in [(110, 150), (240, 160), (370, 150), (500, 150)]:
    b.append(arrow(74, 170, x - 60, y, "ard"))
for x, y in [(110, 300), (240, 300), (370, 300), (500, 300)]:
    b.append(arrow(74, 355, x - 60, y, "ard"))
b.append(arrow(680, 180, 740, 165, "ard"))
b.append(arrow(680, 320, 740, 330, "ard"))
b.append(arrow(680, 400, 740, 360, "ard"))
b.append(arrow(600, 400, 640, 380, "ard"))
b.append(label(410, 470, "הזנק: POST /api/public/chat/start · POST /api/public/chat · POST /api/assignments/run · GET /api/assignments/files/{name}", size=9))
save("diagram-usecases.svg", svg(840, 500, "\n".join(b)))

# ---------------------------------------------------------------- 7. activity: registration chat
b = []
b.append('<text x="400" y="28" class="t" style="font-size:15px">תרשים פעילות — תהליך ההרשמה בשיחה</text>')
steps = [
    ("התחלה", "POST /api/public/chat/start"),
    ("בחירת נופש", "GET /api/public/vacations"),
    ("טלפון", "10 ספרות · זיהוי חוזרת"),
    ("סוג הרשמה", "יחידנית / קבוצתית"),
    ("שם ומייל", "ולידציה"),
    ("נגישות", "כן / לא"),
    ("העדפות", "עד 5 · דירוג 1–5"),
    ("שותפה", "טלפון חברה"),
    ("סיכום", "מחיר משוער · אישור"),
    ("שמירה", "users · vacationers_customers"),
]
for i, (t, s) in enumerate(steps):
    col = i % 5
    row = i // 5
    x = 30 + col * 150
    y = 60 + row * 130
    b.append(f'<rect x="{x}" y="{y}" width="130" height="56" rx="10" class="{"soft" if row == 0 else "box"}"/>')
    b.append(f'<text x="{x + 65}" y="{y + 24}" class="t" style="font-size:11px">{t}</text>')
    b.append(f'<text x="{x + 65}" y="{y + 42}" class="s" style="font-size:9px">{s}</text>')
    if col < 4:
        b.append(arrow(x + 130, y + 28, x + 148, y + 28))
    elif i < len(steps) - 1:
        b.append(arrow(x + 65, y + 56, x + 65, y + 128, "ard"))
b.append('<rect x="30" y="330" width="710" height="40" rx="8" class="warm"/>')
b.append('<text x="385" y="355" class="s" style="fill:#1c2530">בכל שאלה: תשובה חופשית → bot/parser.py (ולידציה) → במידת הצורך bot/llm.py → שמירה ב-bot_sessions</text>')
save("diagram-activity-register.svg", svg(770, 390, "\n".join(b)))

# ---------------------------------------------------------------- 8. activity: assignment
b = []
b.append('<text x="400" y="28" class="t" style="font-size:15px">תרשים פעילות — הרצת שיבוץ</text>')
b.append(box(300, 50, 200, 44, "POST /api/assignments/run", ["VacationID"], "soft"))
b.append(box(300, 120, 200, 44, "AssignmentEngine.run", ["טעינת נופש · מלון · חדרים"], "box"))
b.append(box(300, 190, 200, 44, "Stage 2 · אילוצים", ["C1–C5 · domains"], "box"))
b.append(box(300, 260, 200, 44, "Stage 3 · CP-SAT", ["MRV · 8 workers · 300s"], "box"))
b.append(box(300, 330, 200, 44, "Stage 4 · סטטיסטיקה", ["objective · bound · conflicts"], "box"))
b.append(box(300, 400, 200, 44, "Stage 5 · מטרה", ["S(u,r) + B(u)"], "box"))
b.append(box(300, 470, 200, 44, "Stage 6 · שמירה", ["placements · Excel · explain"], "box"))
for y in (94, 164, 234, 304, 374, 444):
    b.append(arrow(400, y, 400, y + 24))
b.append('<rect x="560" y="250" width="190" height="60" rx="8" class="warm"/>')
b.append('<text x="655" y="274" class="t" style="font-size:11px">INFEASIBLE?</text>')
b.append('<text x="655" y="292" class="s" style="font-size:9px">capacity / partner_unavailable</text>')
b.append(arrow(500, 282, 558, 282, "ard"))
b.append(label(530, 276, "לא", size=8))
b.append('<rect x="40" y="250" width="190" height="60" rx="8" class="grey"/>')
b.append('<text x="135" y="274" class="t" style="font-size:11px">assigned_guard</text>')
b.append('<text x="135" y="292" class="s" style="font-size:9px">ביטול בקשות חוסמות</text>')
b.append(arrow(300, 212, 232, 280, "ard"))
save("diagram-activity-assignment.svg", svg(790, 540, "\n".join(b)))

# ---------------------------------------------------------------- 9. layers
b = []
b.append('<text x="400" y="28" class="t" style="font-size:15px">שכבות המערכת (Layers)</text>')
layers = [
    ("UI — React / TypeScript", "pages/ · components/ · lib/api.ts", "soft"),
    ("Controllers — FastAPI routers", "controllers/*.py · 21 routers · prefix /api", "box"),
    ("Services & Mappers", "services/mapper/*.py · registration_chat · partner_pairing · price/ · assignment/ · bot/", "box"),
    ("Repositories", "services/repository/*.py — SQLAlchemy queries", "box"),
    ("Models", "models/*.py — SQLAlchemy ORM → SQL Server / SQLite", "grey"),
]
for i, (t, s, c) in enumerate(layers):
    y = 50 + i * 74
    b.append(f'<rect x="40" y="{y}" width="720" height="52" rx="8" class="{c}"/>')
    b.append(f'<text x="400" y="{y + 22}" class="t" style="font-size:12px">{t}</text>')
    b.append(f'<text x="400" y="{y + 40}" class="s" style="font-size:9.5px">{s}</text>')
    if i < 4:
        b.append(arrow(400, y + 52, 400, y + 72))
save("diagram-layers.svg", svg(800, 440, "\n".join(b)))
