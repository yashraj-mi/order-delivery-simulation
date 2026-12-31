"""Vehicle types and the rule that picks one for an order.

vclass decides which roads are allowed, speed is in m/s, sizes are in metres.
"""

VEHICLES = {
    "two_wheeler": {"vclass": "motorcycle", "shape": "motorcycle",
                    "length": 2.2, "width": 0.9, "speed": 13.9, "color": (255, 140, 0, 255)},
    "car":         {"vclass": "passenger", "shape": "passenger",
                    "length": 4.3, "width": 1.8, "speed": 13.9, "color": (255, 255, 0, 255)},
    "van":         {"vclass": "delivery", "shape": "delivery",
                    "length": 5.5, "width": 2.0, "speed": 11.1, "color": (0, 255, 255, 255)},
    "truck":       {"vclass": "truck", "shape": "truck",
                    "length": 7.1, "width": 2.4, "speed": 8.3, "color": (255, 0, 255, 255)},
    "bicycle":     {"vclass": "bicycle", "shape": "bicycle",
                    "length": 1.6, "width": 0.65, "speed": 4.2, "color": (255, 255, 255, 255)},
}

# (largest quantity, vehicle type), checked from top to bottom
QUANTITY_RULES = [
    (9, "two_wheeler"),   # 1 to 9
    (19, "van"),          # 10 to 19
]
LARGE_ORDER_VEHICLE = "truck"   # everything above the last rule

# suggested counts when a new warehouse is created
DEFAULT_FLEET = {"two_wheeler": 2, "car": 1, "van": 1, "truck": 1, "bicycle": 2}
