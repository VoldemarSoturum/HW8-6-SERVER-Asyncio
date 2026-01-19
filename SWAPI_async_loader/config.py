from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

# Файл базы в папке проекта
SQLITE_DB_PATH = BASE_DIR / "netology_swapi_db.sqlite3"

SWAPI_BASE = "https://www.swapi.tech/api"
PEOPLE_URL = f"{SWAPI_BASE}/people"
