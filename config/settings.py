"""Paths and environment variables."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_DIR = BASE_DIR / "config"

# override with the NET_FILE environment variable to try another network
NET_FILE = Path(os.environ.get("NET_FILE", BASE_DIR / "network" / "chandkheda.net.xml"))
GUI_SETTINGS_FILE = CONFIG_DIR / "gui_settings.xml"

SUMO_BINARY = os.environ.get("SUMO_BINARY", "sumo-gui")  # "sumo" = no window
SIM_SPEED = float(os.environ.get("SIM_SPEED", "1"))      # simulated seconds per real second
