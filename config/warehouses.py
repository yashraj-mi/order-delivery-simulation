"""Warehouses: location and number of vehicles owned.

To add one, run   python tools/pick_warehouse.py
and paste the printed block inside the list below.
"""

WAREHOUSES = [
    {
        "id": "warehouse_1",
        "lat": 23.10644254037954,
        "lon": 72.6008051633835,
        "fleet": {"two_wheeler": 2, "car": 2, "van": 2, "truck": 1, "bicycle": 3},
    },
    {
        "id": "warehouse_2",
        "lat": 23.106176100316965,
        "lon": 72.58835434913637,
        "fleet": {"two_wheeler": 2, "car": 1, "van": 1, "truck": 1, "bicycle": 2},
    },
    {
        "id": "warehouse_3",
        "lat": 23.100509,
        "lon": 72.589632,
        "fleet": {"two_wheeler": 5, "car": 2, "van": 5, "truck": 1, "bicycle": 0},
    },
]
