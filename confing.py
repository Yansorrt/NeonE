import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
WEBAPP_URL = os.getenv("WEBAPP_URL", "http://localhost:8080")
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", 8080))
DB_PATH = "neon_empire.db"

# Игра
START_BALANCE = 1000
START_ENERGY = 100
MAX_ENERGY = 100
ENERGY_REGEN_PER_MIN = 1

MINE_RESOURCES = {
    "neon":    {"name": "NEON",    "emoji": "💎", "value": 10,  "energy": 5,  "cooldown": 30},
    "gold":    {"name": "Золото",  "emoji": "🥇", "value": 50,  "energy": 10, "cooldown": 60},
    "quantum": {"name": "Квант",   "emoji": "⚛️", "value": 200, "energy": 25, "cooldown": 180},
    "crystal": {"name": "Кристалл","emoji": "🔮", "value": 800, "energy": 50, "cooldown": 600},
}

BUSINESSES = [
    {"id": "office",    "name": "Офис",         "emoji": "🏢", "cost": 5000,    "income": 50},
    {"id": "factory",   "name": "Завод",        "emoji": "🏭", "cost": 50000,   "income": 500},
    {"id": "lab",       "name": "Лаборатория",  "emoji": "🔬", "cost": 500000,  "income": 5000},
    {"id": "spaceport", "name": "Космопорт",    "emoji": "🚀", "cost": 5000000, "income": 50000},
    {"id": "dyson",     "name": "Сфера Дайсона","emoji": "☀️", "cost": 50000000,"income": 500000},
]

MARKET_ASSETS = [
    {"id": "neon_coin",  "name": "NEON Coin",     "emoji": "💎", "base": 100},
    {"id": "cyber_gold", "name": "Cyber Gold",    "emoji": "🥇", "base": 500},
    {"id": "quantum_tok", "name": "Quantum",      "emoji": "⚛️", "base": 2000},
    {"id": "star_frag",  "name": "Star Fragment", "emoji": "⭐", "base": 10000},
    {"id": "dark_matter","name": "Dark Matter",   "emoji": "🌌", "base": 50000},
]

EXPEDITIONS = [
    {"id": "e1", "name": "Заброшенный сервер",   "emoji": "🖥️", "duration": 300,  "reward": 500,   "energy": 10},
    {"id": "e2", "name": "Подземный дата-центр", "emoji": "🏚️", "duration": 900,  "reward": 3000,  "energy": 25},
    {"id": "e3", "name": "Неоновый город",       "emoji": "🌃", "duration": 1800, "reward": 10000, "energy": 50},
    {"id": "e4", "name": "Орбитальная станция",  "emoji": "🛰️", "duration": 3600, "reward": 50000, "energy": 100},
]

DAILY_QUESTS = [
    {"id": "q_mine",   "name": "Добытчик",  "desc": "Добудь 5 ресурсов",   "target": 5, "reward": 1000},
    {"id": "q_arena",  "name": "Боец",      "desc": "Победи 3 раза",       "target": 3, "reward": 2000},
    {"id": "q_market", "name": "Трейдер",   "desc": "Соверши 5 сделок",    "target": 5, "reward": 1500},
    {"id": "q_exp",    "name": "Искатель",  "desc": "Заверши экспедицию",  "target": 1, "reward": 2500},
]

ARENA_WIN = 500
ARENA_LOSE = -200
DAILY_BONUS = 5000