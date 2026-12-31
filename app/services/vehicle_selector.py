"""Choose the vehicle type from the order quantity."""
from config.vehicles import LARGE_ORDER_VEHICLE, QUANTITY_RULES


def select_vehicle(quantity):
    for largest, kind in QUANTITY_RULES:
        if quantity <= largest:
            return kind
    return LARGE_ORDER_VEHICLE
