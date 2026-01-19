import asyncio
import argparse
from typing import Any, Dict, List, Optional

import aiohttp
import aiosqlite
from tqdm import tqdm

from config import SQLITE_DB_PATH, PEOPLE_URL


# --- Настройки ---
HTTP_CONCURRENCY = 20
REQUEST_TIMEOUT = 20
RETRIES = 3

WRITE_BATCH_SIZE = 50


# UPSERT (вставка или обновление)
UPSERT_SQL = """
INSERT INTO sw_people (
    id, name, birth_year, eye_color, gender, hair_color, homeworld, mass, skin_color
)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT(id) DO UPDATE SET
    name       = excluded.name,
    birth_year = excluded.birth_year,
    eye_color  = excluded.eye_color,
    gender     = excluded.gender,
    hair_color = excluded.hair_color,
    homeworld  = excluded.homeworld,
    mass       = excluded.mass,
    skin_color = excluded.skin_color;
"""


def normalize_str(value: Any) -> Optional[str]:
    """
    Приводим значение к строке или None,
    чтобы аккуратно хранить данные в БД.
    """
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, str):
        v = value.strip()
        return v if v else None
    return str(value)


async def fetch_json(
    session: aiohttp.ClientSession,
    url: str,
    sem: asyncio.Semaphore
) -> Dict[str, Any]:
    """
    Делает GET запрос и возвращает JSON.
    Есть RETRY-логика.
    """
    for attempt in range(1, RETRIES + 1):
        try:
            async with sem:
                async with session.get(url) as resp:
                    resp.raise_for_status()
                    return await resp.json()
        except (aiohttp.ClientError, asyncio.TimeoutError):
            if attempt == RETRIES:
                raise
            await asyncio.sleep(0.5 * attempt)

planet_cache: Dict[str, str] = {}
planet_lock = asyncio.Lock()


async def get_planet_name(
    session: aiohttp.ClientSession,
    planet_url: Optional[str],
    http_sem: asyncio.Semaphore
) -> Optional[str]:
    """
    Принимает URL планеты (homeworld) и возвращает её название.
    Используем кэш, чтобы не делать лишние запросы.
    """
    if not planet_url:
        return None

    # если там уже имя, а не URL — просто вернём
    if not planet_url.startswith("http"):
        return normalize_str(planet_url)

    # 1) Проверяем кэш
    async with planet_lock:
        if planet_url in planet_cache:
            return planet_cache[planet_url]

    # 2) Если нет в кэше — качаем планету
    try:
        data = await fetch_json(session, planet_url, http_sem)
        props = (data.get("result", {}) or {}).get("properties", {}) or {}
        planet_name = normalize_str(props.get("name"))
    except Exception:
        planet_name = None

    # 3) Запоминаем результат в кэш (даже если None)
    async with planet_lock:
        planet_cache[planet_url] = planet_name or ""

    return planet_name or None


async def get_all_people_uids(
    session: aiohttp.ClientSession,
    http_sem: asyncio.Semaphore
) -> List[int]:
    """
    Собирает UID всех персонажей через пагинацию /people.
    """
    uids: List[int] = []
    url = f"{PEOPLE_URL}?page=1&limit=10"

    while url:
        data = await fetch_json(session, url, http_sem)

        for item in data.get("results", []):
            uid = item.get("uid")
            if uid and uid.isdigit():
                uids.append(int(uid))

        url = data.get("next")

    return uids


async def fetch_person(
    session: aiohttp.ClientSession,
    uid: int,
    http_sem: asyncio.Semaphore
) -> Dict[str, Any]:
    """
    Получает данные одного персонажа по /people/{uid}
    + дополнительно преобразует homeworld URL -> planet name
    """
    url = f"{PEOPLE_URL}/{uid}"
    data = await fetch_json(session, url, http_sem)

    props = (data.get("result", {}) or {}).get("properties", {}) or {}

    # homeworld из API приходит ссылкой -> преобразуем в название планеты
    homeworld_url = normalize_str(props.get("homeworld"))
    homeworld_name = await get_planet_name(session, homeworld_url, http_sem)

    return {
        "id": uid,
        "birth_year": normalize_str(props.get("birth_year")),
        "eye_color": normalize_str(props.get("eye_color")),
        "gender": normalize_str(props.get("gender")),
        "hair_color": normalize_str(props.get("hair_color")),
        "homeworld": homeworld_name,  # будет "Tatooine", а не ссылка
        "mass": normalize_str(props.get("mass")),
        "name": normalize_str(props.get("name")) or f"unknown_{uid}",
        "skin_color": normalize_str(props.get("skin_color")),
    }



def chunked(data: List[Dict[str, Any]], size: int) -> List[List[Dict[str, Any]]]:
    """
    Режем список на пачки по size элементов.
    """
    return [data[i:i + size] for i in range(0, len(data), size)]


async def insert_people_batch(db: aiosqlite.Connection, batch: List[Dict[str, Any]]) -> None:
    """
    Пишем batch в SQLite через executemany (быстро).
    """
    rows = [
        (
            p["id"],
            p["name"],
            p["birth_year"],
            p["eye_color"],
            p["gender"],
            p["hair_color"],
            p["homeworld"],
            p["mass"],
            p["skin_color"],
        )
        for p in batch
    ]

    await db.executemany(UPSERT_SQL, rows)
    await db.commit()


def parse_args() -> argparse.Namespace:
    """
    CLI режим:
    --fresh = перед загрузкой удалить таблицу (по ТЗ НЕ ОБЯЗАТЕЛЬНО,
    но удобно в тестах)
    """
    parser = argparse.ArgumentParser(description="Async SWAPI loader -> SQLite")
    parser.add_argument(
        "--fresh",
        action="store_true",
        help="Drop and recreate table sw_people before loading (requires migration after)",
    )
    return parser.parse_args()


async def main() -> None:
    args = parse_args()

    timeout = aiohttp.ClientTimeout(total=REQUEST_TIMEOUT)
    http_sem = asyncio.Semaphore(HTTP_CONCURRENCY)

    # ----------------------------------------------------------
    # 0) Если --fresh, то удаляем таблицу (НО ПОСЛЕ НУЖНО migrate!)
    # ----------------------------------------------------------
    if args.fresh:
        async with aiosqlite.connect(SQLITE_DB_PATH) as db:
            await db.execute("DROP TABLE IF EXISTS sw_people;")
            await db.commit()
        print("🧹 Table sw_people dropped. Now run migrate_sqlite.py again!")
        return

    # ----------------------------------------------------------
    # 1) Скачиваем персонажей
    # ----------------------------------------------------------
    async with aiohttp.ClientSession(timeout=timeout) as session:
        uids = await get_all_people_uids(session, http_sem)
        print(f"🔎 Found {len(uids)} people uids")

        tasks = [asyncio.create_task(fetch_person(session, uid, http_sem)) for uid in uids]

        people: List[Dict[str, Any]] = []
        with tqdm(total=len(tasks), desc="⬇️ Downloading people", unit="person") as pbar:
            for coro in asyncio.as_completed(tasks):
                person = await coro
                people.append(person)
                pbar.update(1)

    # ----------------------------------------------------------
    # 2) Пишем в SQLite пачками
    # ----------------------------------------------------------
    batches = chunked(people, WRITE_BATCH_SIZE)

    async with aiosqlite.connect(SQLITE_DB_PATH) as db:
        await db.execute("PRAGMA journal_mode=WAL;")
        await db.execute("PRAGMA synchronous=NORMAL;")

        with tqdm(total=len(people), desc="💾 Writing to SQLite", unit="person") as pbar:
            for batch in batches:
                await insert_people_batch(db, batch)
                pbar.update(len(batch))

    print(f"✅ Loaded into SQLite DB: {SQLITE_DB_PATH}")


if __name__ == "__main__":
    asyncio.run(main())
