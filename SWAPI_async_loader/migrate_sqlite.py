import asyncio
import aiosqlite
from config import SQLITE_DB_PATH

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS sw_people (
    id          INTEGER PRIMARY KEY,
    name        TEXT NOT NULL,
    birth_year  TEXT,
    eye_color   TEXT,
    gender      TEXT,
    hair_color  TEXT,
    homeworld   TEXT,
    mass        TEXT,
    skin_color  TEXT
);
"""

async def migrate() -> None:
    async with aiosqlite.connect(SQLITE_DB_PATH) as db:
        await db.execute("PRAGMA journal_mode=WAL;")
        await db.execute("PRAGMA synchronous=NORMAL;")

        await db.execute(CREATE_TABLE_SQL)
        await db.commit()

    print(f"✅ Migration completed. DB file: {SQLITE_DB_PATH}")

if __name__ == "__main__":
    asyncio.run(migrate())
