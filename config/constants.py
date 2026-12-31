"""Business rules and fixed values."""
from datetime import time
from zoneinfo import ZoneInfo

# ordering hours: START_TIME is included, END_TIME is excluded
TIMEZONE = ZoneInfo("Asia/Kolkata")
START_TIME = time(8, 0)
END_TIME = time(22, 0)

# delivery
DELIVERY_SECONDS = 45          # time spent handing over the parcel
TRAFFIC_BUFFER = 1.2           # +20% for junctions, speeding up and braking
ROAD_SEARCH_RADIUS = 200       # metres from a lat/lon to the nearest road

# map
VIEW_ID = "View #0"
VIEW_MARGIN = 150              # metres of space around the markers
WAREHOUSE_COLOR = (0, 90, 255, 255)
CUSTOMER_COLOR = (255, 0, 0, 255)
