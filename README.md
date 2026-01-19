# Asyncio + aiohttp: выгрузка персонажей Star Wars (SWAPI) в SQLite

Учебный проект по теме **Asyncio**:
асинхронно выгружает **всех персонажей** из публичного API **swapi.tech** и сохраняет их в **SQLite**.

## ✅ Какие данные сохраняются

В базу загружаются следующие поля по каждому персонажу:

- `id` — ID персонажа (uid из API)
- `birth_year`
- `eye_color`
- `gender`
- `hair_color`
- `homeworld` — **название** родной планеты (не ссылка)
- `mass`
- `name`
- `skin_color`

---

## 🧠 Как устроено решение

- **aiohttp** — асинхронная загрузка данных из API
- **asyncio** — конкурентность (`Semaphore`, `as_completed`)
- **aiosqlite** — асинхронная запись в SQLite
- **tqdm** — прогресс-бар для скачивания и записи

Проект разделён на 2 скрипта строго по ТЗ:

1. `migrate_sqlite.py` — **скрипт миграции** (создаёт таблицу)
2. `load_people_sqlite.py` — **скрипт загрузки данных** из API в базу

---

## 📁 Структура проекта

```
.
├─ config.py
├─ migrate_sqlite.py
├─ load_people_sqlite.py
├─ requirements.txt
└─ netology_swapi_db.sqlite3   # появится после запуска
```

---

## ⚙️ Установка и запуск

### 1) Создать виртуальное окружение (рекомендуется)

Windows (PowerShell):
```bash
python -m venv .venv
.venv\Scripts\activate
```

Linux / macOS:
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 2) Установить зависимости

```bash
pip install -r requirements.txt
```

---

## 🧩 Настройки проекта

Файл `config.py` содержит:

- `SQLITE_DB_PATH` — путь к файлу базы SQLite
- `PEOPLE_URL` — адрес эндпоинта `/people`

Пример `config.py`:

```python
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
SQLITE_DB_PATH = BASE_DIR / "netology_swapi_db.sqlite3"

SWAPI_BASE = "https://www.swapi.tech/api"
PEOPLE_URL = f"{SWAPI_BASE}/people"
```

---

## ✅ Запуск строго по ТЗ: миграция → выгрузка

### Шаг 1. Выполнить миграцию (создать таблицу)

```bash
python migrate_sqlite.py
```

После выполнения:
- создастся файл базы `netology_swapi_db.sqlite3`
- появится таблица `sw_people`

### Шаг 2. Выгрузить всех персонажей из SWAPI и загрузить в SQLite

```bash
python load_people_sqlite.py
```

Во время работы:
- отображается прогресс скачивания персонажей
- отображается прогресс записи в SQLite

---

## 🧹 Запуск “с нуля” (опционально)

Если нужно очистить таблицу и загрузить всё заново:

1) удалить таблицу:
```bash
python load_people_sqlite.py --fresh
```

2) создать таблицу заново:
```bash
python migrate_sqlite.py
```

3) загрузить данные:
```bash
python load_people_sqlite.py
```

---

## 🔍 Проверка результата

### Вариант 1: через sqlite3 (CLI)

```bash
sqlite3 netology_swapi_db.sqlite3
```

```sql
.tables
SELECT COUNT(*) FROM sw_people;
SELECT id, name, gender, homeworld FROM sw_people ORDER BY id LIMIT 10;
.quit
```

### Вариант 2: через Python

Создай файл `check_db.py`:

```python
import sqlite3

con = sqlite3.connect("netology_swapi_db.sqlite3")
cur = con.cursor()

print("COUNT:", cur.execute("SELECT COUNT(*) FROM sw_people").fetchone()[0])
print(cur.execute(
    "SELECT id, name, gender, homeworld FROM sw_people ORDER BY id LIMIT 10"
).fetchall())
```

Запусти:
```bash
python check_db.py
```

---

## 🏎️ Настройки скорости (при необходимости)

В `load_people_sqlite.py` есть параметры:

- `HTTP_CONCURRENCY` — количество одновременных HTTP-запросов
- `WRITE_BATCH_SIZE` — размер пачки вставки в SQLite
- `RETRIES` — количество повторных попыток при сетевых ошибках

---

## 🧾 Используемые технологии

- Python 3.10+ (рекомендуется 3.11)
- aiohttp
- asyncio
- aiosqlite
- tqdm

---

## 💡 Примечание про PyCharm Community

В PyCharm **Community Edition** нет встроенного окна **Database**.
Чтобы открыть SQLite базу через GUI можно использовать:

- **DB Browser for SQLite**
- **DBeaver Community**

---

## 📄 Назначение проекта

Проект предназначен для выполнения учебного задания Netology по теме **асинхронного программирования** (Asyncio).
