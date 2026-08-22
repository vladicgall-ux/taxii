from typing import List

from config import SEARCH_RADIUS_KM, DRIVERS_TO_NOTIFY
from database.db import get_available_drivers
from database.models import Driver
from services.pricing import calc_distance_km


async def find_nearest_drivers(pickup_lat: float, pickup_lon: float) -> List[Driver]:
    """Возвращает список ближайших свободных водителей в радиусе поиска,
    отсортированных по расстоянию, максимум DRIVERS_TO_NOTIFY штук."""
    drivers = await get_available_drivers()

    candidates = []
    for driver in drivers:
        dist = calc_distance_km(pickup_lat, pickup_lon, driver.current_lat, driver.current_lon)
        if dist <= SEARCH_RADIUS_KM:
            candidates.append((dist, driver))

    candidates.sort(key=lambda x: x[0])
    return [d for _, d in candidates[:DRIVERS_TO_NOTIFY]]
