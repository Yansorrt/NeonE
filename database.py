import aiosqlite
import time
from config import DB_PATH, START_BALANCE, START_ENERGY, MARKET_ASSETS

async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            first_name TEXT,
            balance INTEGER DEFAULT 1000,
            energy INTEGER DEFAULT 100,
            reputation INTEGER DEFAULT 0,
            total_earned INTEGER DEFAULT 0,
            level INTEGER DEFAULT 1,
            created_at INTEGER DEFAULT (strftime('%s','now')),
            last_energy_regen INTEGER DEFAULT (strftime('%s','now')),
            last_daily INTEGER DEFAULT 0,
            clan_id INTEGER DEFAULT 0,
            wins INTEGER DEFAULT 0,
            losses INTEGER DEFAULT 0,
            last_seen INTEGER DEFAULT (strftime('%s','now'))
        );
        CREATE TABLE IF NOT EXISTS business (
            user_id INTEGER, business_id TEXT, count INTEGER DEFAULT 0,
            PRIMARY KEY (user_id, business_id)
        );
        CREATE TABLE IF NOT EXISTS market_holdings (
            user_id INTEGER, asset_id TEXT, amount INTEGER DEFAULT 0,
            PRIMARY KEY (user_id, asset_id)
        );
        CREATE TABLE IF NOT EXISTS market_prices (
            asset_id TEXT PRIMARY KEY, price INTEGER
        );
        CREATE TABLE IF NOT EXISTS expeditions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER, expedition_id TEXT, end_time INTEGER,
            done INTEGER DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS quests_progress (
            user_id INTEGER, quest_id TEXT, progress INTEGER DEFAULT 0,
            claimed INTEGER DEFAULT 0, date TEXT,
            PRIMARY KEY (user_id, quest_id, date)
        );
        CREATE TABLE IF NOT EXISTS friends (
            user_id INTEGER, friend_id INTEGER,
            PRIMARY KEY (user_id, friend_id)
        );
        CREATE TABLE IF NOT EXISTS clans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE, owner_id INTEGER,
            created_at INTEGER DEFAULT (strftime('%s','now'))
        );
        CREATE TABLE IF NOT EXISTS clan_members (
            clan_id INTEGER, user_id INTEGER, role TEXT DEFAULT 'member',
            PRIMARY KEY (clan_id, user_id)
        );
        CREATE TABLE IF NOT EXISTS chat_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER, text TEXT,
            created_at INTEGER DEFAULT (strftime('%s','now'))
        );
        CREATE TABLE IF NOT EXISTS mine_cooldowns (
            user_id INTEGER, resource_id TEXT, last_mined INTEGER DEFAULT 0,
            PRIMARY KEY (user_id, resource_id)
        );
        """)
        for a in MARKET_ASSETS:
            await db.execute(
                "INSERT OR IGNORE INTO market_prices (asset_id, price) VALUES (?, ?)",
                (a["id"], a["base"])
            )
        await db.commit()

async def get_user(user_id):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM users WHERE user_id=?", (user_id,)) as cur:
            row = await cur.fetchone()
            return dict(row) if row else None

async def create_user(user_id, username, first_name):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR IGNORE INTO users (user_id, username, first_name) VALUES (?, ?, ?)",
            (user_id, username or "", first_name or "")
        )
        await db.commit()

async def update_user(user_id, **kwargs):
    if not kwargs: return
    fields = ", ".join(f"{k}=?" for k in kwargs)
    values = list(kwargs.values()) + [user_id]
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(f"UPDATE users SET {fields} WHERE user_id=?", values)
        await db.commit()

async def add_balance(user_id, amount):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE users SET balance = balance + ?, total_earned = total_earned + MAX(?, 0) WHERE user_id=?",
            (amount, amount, user_id)
        )
        await db.commit()

async def regen_energy(user_id):
    user = await get_user(user_id)
    if not user: return
    now = int(time.time())
    minutes_passed = (now - user["last_energy_regen"]) // 60
    if minutes_passed > 0 and user["energy"] < 100:
        new_energy = min(100, user["energy"] + minutes_passed)
        await update_user(user_id, energy=new_energy, last_energy_regen=now)

async def get_businesses(user_id):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT business_id, count FROM business WHERE user_id=?", (user_id,)) as cur:
            rows = await cur.fetchall()
            return {r[0]: r[1] for r in rows}

async def get_holdings(user_id):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT asset_id, amount FROM market_holdings WHERE user_id=?", (user_id,)) as cur:
            rows = await cur.fetchall()
            return {r[0]: r[1] for r in rows}

async def get_prices():
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT asset_id, price FROM market_prices") as cur:
            rows = await cur.fetchall()
            return {r[0]: r[1] for r in rows}

async def get_quests(user_id):
    date = time.strftime("%Y-%m-%d")
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT quest_id, progress, claimed FROM quests_progress WHERE user_id=? AND date=?",
            (user_id, date)
        ) as cur:
            rows = await cur.fetchall()
            prog = {r[0]: {"progress": r[1], "claimed": bool(r[2])} for r in rows}
    from config import DAILY_QUESTS
    result = []
    for q in DAILY_QUESTS:
        p = prog.get(q["id"], {"progress": 0, "claimed": False})
        result.append({**q, **p})
    return result

async def quest_progress(user_id, quest_id, amount=1):
    date = time.strftime("%Y-%m-%d")
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO quests_progress (user_id, quest_id, progress, date) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(user_id, quest_id, date) DO UPDATE SET progress = progress + ?",
            (user_id, quest_id, amount, date, amount)
        )
        await db.commit()

async def get_active_expedition(user_id):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM expeditions WHERE user_id=? AND done=0 AND end_time > ?",
            (user_id, int(time.time()))
        ) as cur:
            row = await cur.fetchone()
            return dict(row) if row else None

async def get_mine_cooldown(user_id, resource_id):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT last_mined FROM mine_cooldowns WHERE user_id=? AND resource_id=?",
            (user_id, resource_id)
        ) as cur:
            row = await cur.fetchone()
            return row[0] if row else 0

async def set_mine_cooldown(user_id, resource_id):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR REPLACE INTO mine_cooldowns (user_id, resource_id, last_mined) VALUES (?, ?, ?)",
            (user_id, resource_id, int(time.time()))
        )
        await db.commit()