from geopy.distance import geodesic

from config import BASE_FARE, PRICE_PER_KM


def calc_distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    return round(geodesic((lat1, lon1), (lat2, lon2)).km, 2)


def calc_price(distance_km: float) -> float:
    price = BASE_FARE + distance_km * PRICE_PER_KM
    return round(price, 0)
