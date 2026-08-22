import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "")

BASE_FARE = float(os.getenv("BASE_FARE", 100))
PRICE_PER_KM = float(os.getenv("PRICE_PER_KM", 25))
DRIVERS_TO_NOTIFY = int(os.getenv("DRIVERS_TO_NOTIFY", 3))
SEARCH_RADIUS_KM = float(os.getenv("SEARCH_RADIUS_KM", 15))

DB_PATH = os.getenv("DATABASE_PATH", "taxi.db")
DB_URL = f"sqlite+aiosqlite:///{DB_PATH}"
