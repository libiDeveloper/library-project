# ============================================================
# Smart Stay — השרת (FastAPI) כולל את ה-frontend הבנוי
#
# שלב 1: בניית ה-frontend (React + Vite) לתוך frontend/dist
# שלב 2: השרת מגיש גם את ה-API וגם את האתר מדיסק אחד
# ============================================================

FROM node:22-bookworm-slim AS frontend
WORKDIR /app/frontend

# קודם רק קובצי התלויות — כדי לנצל את שכבת ה-cache של Docker
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY frontend/ ./
RUN npm run build


FROM python:3.12-slim AS runtime

# ------------------------------------------------------------
# דרייברים למסד: pyodbc דורש את מנהל החיבור ל-SQL Server.
# FreeTDS הוא מנהל החיבור החופשי תחת Debian — בלי תלות ברישיון.
# אם משתמשים ב-SQLite/PostgreSQL בלבד אפשר להסיר את הבלוק.
# ------------------------------------------------------------
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update \
    && apt-get install -y --no-install-recommends unixodbc freetds-bin tdsodbc curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt ./
# pyodbc ו-ortools נבנים/מורדים מהקבצים המוכנים — אין צורך במהדר
RUN pip install --no-cache-dir -r requirements.txt

COPY . ./
COPY --from=frontend /app/frontend/dist ./frontend/dist

# משתמש לא-שורש: השרת לא צריך הרשאות מערכת
RUN useradd --create-home --uid 1000 appuser \
    && chown -R appuser:appuser /app
USER appuser

ENV APP_ENV=production \
    PYTHONUNBUFFERED=1 \
    PYTHONIOENCODING=utf-8 \
    PORT=8000

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD curl -fsS "http://127.0.0.1:${PORT}/api/health" || exit 1

# workers=1 בכוונה: ACTIVE_TOKENS של מנהלי המערכת נשמרים בזיכרון התהליך.
# לפני מעבר לכמה תהליכים צריך להעביר אותם למסד או ל-Redis.
CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT} --workers 1"]
