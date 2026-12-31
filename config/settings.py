"""Paths and environment variables."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_DIR = BASE_DIR / "config"

# ===== CHANGE THIS LINE TO USE ANOTHER NETWORK =====
# path relative to the project folder, or a full path
NETWORK_FILE = "network/chandkheda.net.xml"
# ====================================================

# the NET_FILE environment variable or --net overrides the line above
NET_FILE = BASE_DIR / os.environ.get("NET_FILE", NETWORK_FILE)

WAREHOUSE_DIR = CONFIG_DIR / "warehouses"   # one JSON file per network
GUI_SETTINGS_FILE = CONFIG_DIR / "gui_settings.xml"

SUMO_BINARY = os.environ.get("SUMO_BINARY", "sumo-gui")  # "sumo" = no window
SIM_SPEED = float(os.environ.get("SIM_SPEED", "1"))      # simulated seconds per real second
