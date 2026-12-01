from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
import time
import random
import aiosqlite
from config import (DB_PATH, MINE_RESOURCES, BUSINESSES, MARKET_ASSETS,
                    EXPEDITIONS, DAILY_QUESTS, ARENA_WIN, ARENA_LOSE, DAILY_BONUS)
from database import (get_user, create_user, update_user, add_balance, regen_energy,
                      get_businesses, get_holdings, get_prices, get_quests,
                      quest_progress, get_active_expedition, get_mine_cooldown,
                      set_mine_cooldown)

app = FastAPI()

# === МОДЕЛИ ===
class AuthData(BaseModel):
    user_id: int
    username: str = ""
    first_name: str = ""

class ActionData(BaseModel):
    user_id: int

class MineData(BaseModel):
    user_id: int
    resource_id: str

class BusinessData(BaseModel):
    user_id: int
    business_id: str

class MarketData(BaseModel):
    user_id: int
    asset_id: str
    action: str  # buy / sell
    amount: int = 1

class FightData(BaseModel):
    user_id: int
    opponent_id: int

class ExpeditionData(BaseModel):
    user_id: int
    expedition_id: str

class QuestClaimData(BaseModel):
    user_id: int
    quest_id: str

class ChatData(BaseModel):
    user_id: int
    text: str

class FriendData(BaseModel):
    user_id: int
    friend_id: int

class ClanCreateData(BaseModel):
    user_id: int
    name: str

# === ХЕЛПЕРЫ ===
def calc_user_stats(user, businesses, prices, holdings):
    """Считает доход/сек и прочее"""
    income_per_min = 0
    for b in BUSINESSES:
        cnt = businesses.get(b["id"], 0)
        income_per_min += cnt * b["income"]
    income_per_sec = income_per_min / 60

    holdings_value = 0
    for aid, amount in holdings.items():
        holdings_value += prices.get(aid, 0) * amount

    return {
        "income_per_sec": round(income_per_sec, 2),
        "income_per_min": income_per_min,
        "holdings_value": holdings_value,
    }

# === AUTH ===
@app.post("/api/auth")
async def auth(data: AuthData):
    user = await get_user(data.user_id)
    if not user:
        await create_user(data.user_id, data.username, data.first_name)
        user = await get_user(data.user_id)
    await regen_energy(data.user_id)
    user = await get_user(data.user_id)
    await update_user(data.user_id, last_seen=int(time.time()))

    businesses = await get_businesses(data.user_id)
    prices = await get_prices()
    holdings = await get_holdings(data.user_id)
    stats = calc_user_stats(user, businesses, prices, holdings)

    # Активные экспедиции
    exp = await get_active_expedition(data.user_id)
    if exp:
        from config import EXPEDITIONS
        e = next((x for x in EXPEDITIONS if x["id"] == exp["expedition_id"]), None)
        exp_info = {
            "name": e["name"] if e else "—",
            "emoji": e["emoji"] if e else "❓",
            "end_time": exp["end_time"],
            "reward": e["reward"] if e else 0,
        }
    else:
        exp_info = None

    return {
        "user": user,
        **stats,
        "businesses": businesses,
        "holdings": holdings,
        "prices": prices,
        "active_expedition": exp_info,
        "config": {
            "mine_resources": MINE_RESOURCES,
            "businesses": BUSINESSES,
            "market_assets": MARKET_ASSETS,
            "expeditions": EXPEDITIONS,
            "arena_win": ARENA_WIN,
            "arena_lose": ARENA_LOSE,
            "daily_bonus": DAILY_BONUS,
        }
    }

# === ПРОФИЛЬ ===
@app.post("/api/profile")
async def profile(data: ActionData):
    await regen_energy(data.user_id)
    user = await get_user(data.user_id)
    if not user: raise HTTPException(404)
    businesses = await get_businesses(data.user_id)
    prices = await get_prices()
    holdings = await get_holdings(data.user_id)
    stats = calc_user_stats(user, businesses, prices, holdings)

    # Друзья
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT COUNT(*) FROM friends WHERE user_id=?", (data.user_id,)
        ) as cur:
            friends_count = (await cur.fetchone())[0]
        # Клан
        clan = None
        if user["clan_id"]:
            db.row_factory = aiosqlite.Row
            async with db.execute("SELECT * FROM clans WHERE id=?", (user["clan_id"],)) as cur:
                clan = await cur.fetchone()
            if clan: clan = dict(clan)

    return {"user": user, **stats, "friends_count": friends_count, "clan": clan}

# === ШАХТА ===
@app.post("/api/mine")
async def mine(data: MineData):
    user = await get_user(data.user_id)
    if not user: raise HTTPException(404)
    await regen_energy(data.user_id)
    user = await get_user(data.user_id)

    r = MINE_RESOURCES.get(data.resource_id)
    if not r: raise HTTPException(400, "Unknown resource")

    if user["energy"] < r["energy"]:
        raise HTTPException(400, f"Не хватает энергии. Нужно {r['energy']}")

    # Проверка кулдауна
    last = await get_mine_cooldown(data.user_id, data.resource_id)
    if time.time() - last < r["cooldown"]:
        left = int(r["cooldown"] - (time.time() - last))
        raise HTTPException(400, f"Кулдаун: {left}с")

    # Списываем энергию, добавляем баланс
    await update_user(data.user_id, energy=user["energy"] - r["energy"])
    await add_balance(data.user_id, r["value"])
    await set_mine_cooldown(data.user_id, data.resource_id)
    await quest_progress(data.user_id, "q_mine")

    # Уровень
    new_total = user["total_earned"] + r["value"]
    new_level = 1 + new_total // 10000
    if new_level > user["level"]:
        await update_user(data.user_id, level=new_level, reputation=user["reputation"] + 1)

    return {"success": True, "gained": r["value"], "resource": r}

# === БИЗНЕС ===
@app.post("/api/buy_business")
async def buy_business(data: BusinessData):
    user = await get_user(data.user_id)
    if not user: raise HTTPException(404)
    b = next((x for x in BUSINESSES if x["id"] == data.business_id), None)
    if not b: raise HTTPException(400, "Unknown business")
    if user["balance"] < b["cost"]:
        raise HTTPException(400, f"Нужно {b['cost']:,} NEON")
    await update_user(data.user_id, balance=user["balance"] - b["cost"])
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO business (user_id, business_id, count) VALUES (?, ?, 1) "
            "ON CONFLICT(user_id, business_id) DO UPDATE SET count = count + 1",
            (data.user_id, data.business_id)
        )
        await db.commit()
    return {"success": True, "business": b}

# === БИРЖА ===
@app.post("/api/market")
async def market(data: MarketData):
    user = await get_user(data.user_id)
    if not user: raise HTTPException(404)
    prices = await get_prices()
    holdings = await get_holdings(data.user_id)
    price = prices.get(data.asset_id)
    if not price: raise HTTPException(400, "Unknown asset")

    if data.action == "buy":
        cost = price * data.amount
        if user["balance"] < cost: raise HTTPException(400, f"Нужно {cost:,} NEON")
        await update_user(data.user_id, balance=user["balance"] - cost)
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT INTO market_holdings (user_id, asset_id, amount) VALUES (?, ?, ?) "
                "ON CONFLICT(user_id, asset_id) DO UPDATE SET amount = amount + ?",
                (data.user_id, data.asset_id, data.amount, data.amount)
            )
            await db.commit()
        await quest_progress(data.user_id, "q_market")
        return {"success": True, "action": "buy", "cost": cost}

    elif data.action == "sell":
        have = holdings.get(data.asset_id, 0)
        if have < data.amount: raise HTTPException(400, "Не хватает активов")
        gain = price * data.amount
        await add_balance(data.user_id, gain)
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "UPDATE market_holdings SET amount = amount - ? WHERE user_id=? AND asset_id=?",
                (data.amount, data.user_id, data.asset_id)
            )
            await db.commit()
        await quest_progress(data.user_id, "q_market")
        return {"success": True, "action": "sell", "gain": gain}

    raise HTTPException(400, "Unknown action")

# === АРЕНА ===
@app.post("/api/arena/opponents")
async def arena_opponents(data: ActionData):
    user = await get_user(data.user_id)
    if not user: raise HTTPException(404)
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM users WHERE user_id != ? AND last_seen > ? "
            "ORDER BY ABS(level - ?) LIMIT 10",
            (data.user_id, int(time.time()) - 3600, user["level"])
        ) as cur:
            rows = await cur.fetchall()
    return {"opponents": [dict(r) for r in rows]}

@app.post("/api/arena/fight")
async def arena_fight(data: FightData):
    user = await get_user(data.user_id)
    opp = await get_user(data.opponent_id)
    if not user or not opp: raise HTTPException(404)

    user_power = user["balance"] + user["level"] * 1000 + user["reputation"] * 100
    opp_power = opp["balance"] + opp["level"] * 1000 + opp["reputation"] * 100
    chance = max(0.1, min(0.9, user_power / (user_power + opp_power)))
    win = random.random() < chance

    if win:
        await update_user(data.user_id, balance=user["balance"] + ARENA_WIN,
                          wins=user["wins"] + 1, reputation=user["reputation"] + 5)
        await add_balance(data.opponent_id, ARENA_LOSE)
        await update_user(data.opponent_id, losses=opp["losses"] + 1)
        await quest_progress(data.user_id, "q_arena")
        result = {"win": True, "change": ARENA_WIN}
    else:
        await update_user(data.user_id, balance=user["balance"] + ARENA_LOSE,
                          losses=user["losses"] + 1)
        await add_balance(data.opponent_id, ARENA_WIN)
        await update_user(data.opponent_id, wins=opp["wins"] + 1, reputation=opp["reputation"] + 5)
        result = {"win": False, "change": ARENA_LOSE}

    return {"success": True, **result, "opponent": opp["first_name"]}

# === ЭКСПЕДИЦИИ ===
@app.post("/api/expedition/start")
async def exp_start(data: ExpeditionData):
    user = await get_user(data.user_id)
    if not user: raise HTTPException(404)
    e = next((x for x in EXPEDITIONS if x["id"] == data.expedition_id), None)
    if not e: raise HTTPException(400, "Unknown expedition")
    if user["energy"] < e["energy"]:
        raise HTTPException(400, f"Нужно {e['energy']} энергии")

    active = await get_active_expedition(data.user_id)
    if active: raise HTTPException(400, "Уже есть активная экспедиция")

    end_time = int(time.time()) + e["duration"]
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO expeditions (user_id, expedition_id, end_time) VALUES (?, ?, ?)",
            (data.user_id, data.expedition_id, end_time)
        )
        await db.commit()
    await update_user(data.user_id, energy=user["energy"] - e["energy"])
    return {"success": True, "end_time": end_time, "expedition": e}

@app.post("/api/expedition/claim")
async def exp_claim(data: ActionData):
    user = await get_user(data.user_id)
    if not user: raise HTTPException(404)
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM expeditions WHERE user_id=? AND done=0 AND end_time <= ? LIMIT 1",
            (data.user_id, int(time.time()))
        ) as cur:
            row = await cur.fetchone()
    if not row: raise HTTPException(400, "Нет готовых экспедиций")
    e = next((x for x in EXPEDITIONS if x["id"] == row["expedition_id"]), None)
    if not e: raise HTTPException(400, "Unknown expedition")

    await add_balance(data.user_id, e["reward"])
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE expeditions SET done=1 WHERE id=?", (row["id"],))
        await db.commit()
    await quest_progress(data.user_id, "q_exp")
    return {"success": True, "reward": e["reward"], "expedition": e}

# === КВЕСТЫ ===
@app.post("/api/quests")
async def quests(data: ActionData):
    return {"quests": await get_quests(data.user_id)}

@app.post("/api/quest/claim")
async def quest_claim(data: QuestClaimData):
    q = next((x for x in DAILY_QUESTS if x["id"] == data.quest_id), None)
    if not q: raise HTTPException(400, "Unknown quest")
    date = time.strftime("%Y-%m-%d")
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM quests_progress WHERE user_id=? AND quest_id=? AND date=?",
            (data.user_id, data.quest_id, date)
        ) as cur:
            row = await cur.fetchone()
    if not row or row["progress"] < q["target"]:
        raise HTTPException(400, "Ещё не выполнено")
    if row["claimed"]:
        raise HTTPException(400, "Уже получено")
    await add_balance(data.user_id, q["reward"])
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE quests_progress SET claimed=1 WHERE user_id=? AND quest_id=? AND date=?",
            (data.user_id, data.quest_id, date)
        )
        await db.commit()
    return {"success": True, "reward": q["reward"]}

# === ДРУЗЬЯ ===
@app.post("/api/friends/list")
async def friends_list(data: ActionData):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT u.* FROM users u JOIN friends f ON f.friend_id = u.user_id WHERE f.user_id=?",
            (data.user_id,)
        ) as cur:
            rows = await cur.fetchall()
    return {"friends": [dict(r) for r in rows]}

@app.post("/api/friends/add")
async def friends_add(data: FriendData):
    if data.user_id == data.friend_id:
        raise HTTPException(400, "Нельзя добавить себя")
    friend = await get_user(data.friend_id)
    if not friend: raise HTTPException(400, "Игрок не найден (он должен запустить бота)")
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT OR IGNORE INTO friends (user_id, friend_id) VALUES (?, ?)",
                         (data.user_id, data.friend_id))
        await db.commit()
    return {"success": True, "friend": friend}

# === КЛАН ===
@app.post("/api/clan/my")
async def clan_my(data: ActionData):
    user = await get_user(data.user_id)
    if not user or not user["clan_id"]: raise HTTPException(404)
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM clans WHERE id=?", (user["clan_id"],)) as cur:
            clan = await cur.fetchone()
        async with db.execute("SELECT u.*, cm.role FROM users u JOIN clan_members cm ON cm.user_id = u.user_id WHERE cm.clan_id=?", (user["clan_id"],)) as cur:
            members = await cur.fetchall()
    return {"clan": dict(clan), "members": [dict(m) for m in members]}

@app.post("/api/clan/create")
async def clan_create(data: ClanCreateData):
    user = await get_user(data.user_id)
    if not user: raise HTTPException(404)
    if user["clan_id"]: raise HTTPException(400, "Ты уже в клане")
    if len(data.name) < 3 or len(data.name) > 20:
        raise HTTPException(400, "Название 3–20 символов")
    if user["balance"] < 10000:
        raise HTTPException(400, "Нужно 10 000 NEON")
    try:
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("UPDATE users SET balance = balance - 10000 WHERE user_id=?", (data.user_id,))
            cur = await db.execute("INSERT INTO clans (name, owner_id) VALUES (?, ?)", (data.name, data.user_id))
            clan_id = cur.lastrowid
            await db.execute("INSERT INTO clan_members (clan_id, user_id, role) VALUES (?, ?, 'owner')",
                             (clan_id, data.user_id))
            await db.execute("UPDATE users SET clan_id=? WHERE user_id=?", (clan_id, data.user_id))
            await db.commit()
        return {"success": True, "clan_id": clan_id}
    except Exception:
        raise HTTPException(400, "Клан с таким названием уже есть")

@app.post("/api/clan/list")
async def clan_list(data: ActionData):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT c.*, (SELECT COUNT(*) FROM clan_members WHERE clan_id=c.id) as members "
            "FROM clans c ORDER BY members DESC LIMIT 20"
        ) as cur:
            rows = await cur.fetchall()
    return {"clans": [dict(r) for r in rows]}

@app.post("/api/clan/join")
async def clan_join(data: dict):
    user_id = data.get("user_id")
    clan_id = data.get("clan_id")
    user = await get_user(user_id)
    if not user: raise HTTPException(404)
    if user["clan_id"]: raise HTTPException(400, "Ты уже в клане")
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT INTO clan_members (clan_id, user_id) VALUES (?, ?)", (clan_id, user_id))
        await db.execute("UPDATE users SET clan_id=? WHERE user_id=?", (clan_id, user_id))
        await db.commit()
    return {"success": True}

@app.post("/api/clan/leave")
async def clan_leave(data: ActionData):
    await update_user(data.user_id, clan_id=0)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM clan_members WHERE user_id=?", (data.user_id,))
        await db.commit()
    return {"success": True}

# === ЧАТ ===
@app.post("/api/chat/send")
async def chat_send(data: ChatData):
    if len(data.text) > 300:
        raise HTTPException(400, "Макс 300 символов")
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT INTO chat_messages (user_id, text) VALUES (?, ?)",
                         (data.user_id, data.text))
        await db.commit()
    return {"success": True}

@app.post("/api/chat/messages")
async def chat_messages(data: ActionData):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT c.*, u.first_name FROM chat_messages c "
            "JOIN users u ON u.user_id = c.user_id ORDER BY c.id DESC LIMIT 50"
        ) as cur:
            rows = await cur.fetchall()
    return {"messages": [dict(r) for r in reversed(rows)]}

# === СТАТИСТИКА ===
@app.post("/api/top")
async def top(data: dict):
    mode = data.get("mode", "balance")
    order = "balance" if mode == "balance" else "wins"
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(f"SELECT * FROM users ORDER BY {order} DESC LIMIT 20") as cur:
            rows = await cur.fetchall()
    return {"top": [dict(r) for r in rows]}

# === БОНУСЫ ===
@app.post("/api/daily")
async def daily(data: ActionData):
    user = await get_user(data.user_id)
    if not user: raise HTTPException(404)
    now = int(time.time())
    if now - user["last_daily"] < 86400:
        left = 86400 - (now - user["last_daily"])
        raise HTTPException(400, f"Через {left//3600}ч {(left%3600)//60}м")
    await update_user(data.user_id, balance=user["balance"] + DAILY_BONUS, last_daily=now)
    return {"success": True, "reward": DAILY_BONUS}

# === СТАТИЧЕСКИЕ ФАЙЛЫ ===
@app.get("/")
async def index():
    return FileResponse("webapp/index.html")

app.mount("/static", StaticFiles(directory="webapp"), name="static")