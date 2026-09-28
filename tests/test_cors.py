"""בדיקות הגדרת CORS: ב-dev מותר מקור Vite, בפרודקשן רק מקורות מוגדרים."""

import importlib

import main


def _reload_with(monkeypatch, **env):
    for key in ("APP_ENV", "CORS_ALLOW_ORIGINS"):
        monkeypatch.delenv(key, raising=False)
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    return importlib.reload(main)


def _cors_middleware(app):
    return [m for m in app.user_middleware if m.cls.__name__ == "CORSMiddleware"][-1]


def test_development_allows_vite_origin(monkeypatch):
    module = _reload_with(monkeypatch, APP_ENV="development")
    options = _cors_middleware(module.app).kwargs
    assert "http://localhost:5173" in options["allow_origins"]
    assert options["allow_origin_regex"]
    importlib.reload(main)


def test_production_uses_only_configured_origins(monkeypatch):
    module = _reload_with(
        monkeypatch,
        APP_ENV="production",
        CORS_ALLOW_ORIGINS="https://smart-stay.example.org",
    )
    options = _cors_middleware(module.app).kwargs
    assert options["allow_origins"] == ["https://smart-stay.example.org"]
    assert options["allow_origin_regex"] is None
    importlib.reload(main)
