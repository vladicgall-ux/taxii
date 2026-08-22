from aiogram.fsm.state import State, StatesGroup


class ClientOrder(StatesGroup):
    waiting_pickup = State()      # ждём геолокацию отправления
    waiting_destination = State()  # ждём геолокацию/адрес назначения
    confirming = State()          # подтверждение заказа
    searching = State()           # идёт поиск водителя
    in_trip = State()             # поездка в процессе
    waiting_rating = State()      # ждём оценку после поездки


class DriverRegistration(StatesGroup):
    waiting_car_model = State()
    waiting_car_plate = State()


class DriverTrip(StatesGroup):
    waiting_live_location = State()
    on_trip = State()
