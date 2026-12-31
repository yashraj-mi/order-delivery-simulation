"""Turn the warehouse config into objects and catch mistakes early."""
from app.models import Warehouse
from config.vehicles import LARGE_ORDER_VEHICLE, QUANTITY_RULES, VEHICLES
from config.warehouses import WAREHOUSES


def load_warehouses(entries=WAREHOUSES):
    """Return a list of Warehouse objects.

    Raises:
        ValueError: If the config has a mistake.
    """
    for _, kind in [*QUANTITY_RULES, (None, LARGE_ORDER_VEHICLE)]:
        if kind not in VEHICLES:
            raise ValueError(f"Quantity rule uses unknown vehicle type: {kind}")

    warehouses, seen = [], set()
    for entry in entries:
        name, lat, lon = entry["id"], entry["lat"], entry["lon"]
        if name in seen:
            raise ValueError(f"Duplicate warehouse id: {name}")
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise ValueError(f"{name}: latitude/longitude out of range")
        for kind, count in entry["fleet"].items():
            if kind not in VEHICLES:
                raise ValueError(f"{name}: unknown vehicle type: {kind}")
            if not isinstance(count, int) or count < 0:
                raise ValueError(f"{name}: {kind} count must be 0 or more")
        seen.add(name)
        warehouses.append(Warehouse(name, lat, lon, dict(entry["fleet"])))
    if not warehouses:
        raise ValueError("No warehouses configured")
    return warehouses
