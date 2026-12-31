# Delivery Management (SUMO + TraCI)

A console app that takes delivery orders, picks the warehouse that can deliver
earliest, reserves a vehicle from a limited fleet and simulates the round trip
in SUMO.

## Requirements

- Python 3.10 or newer
- SUMO 1.20 or newer (installed by `requirements.txt`, or your own install with `SUMO_HOME` set)

## Setup

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Choose your network

The app runs on any SUMO network that has geo-coordinates (for example, one built
from OpenStreetMap, see [network/README.md](network/README.md)).

Either save it as `network/map.net.xml`, or change this line in `config/settings.py`:

```python
NETWORK_FILE = "network/map.net.xml"
```

To try another network for one run only:

```bash
python main.py --net path/to/other.net.xml
```

## First run

```bash
python main.py
```

A new network has no warehouses, so the app first asks you to create one:

1. The map opens. Right-click the spot and choose **Copy cursor geo-position to clipboard**.
2. Back in the terminal, confirm the location, give an id and the vehicle counts.
3. Add more, or answer `N`. The app then starts taking orders.

Warehouses are saved in `config/warehouses/<network name>.json`, so each network
keeps its own.

## Commands

| Command | What it does |
|---|---|
| `python main.py` | take orders |
| `python main.py add-warehouse` | pick warehouses on the map |
| `python main.py add-warehouse --manual` | paste the positions yourself |
| `python main.py add-warehouse --at LAT LON` | create one without a window |
| `python main.py list-warehouses` | show warehouses of this network |
| `python main.py remove-warehouse ID` | delete one |

Add `--net FILE` to any command to use another network.

## Settings

| Variable      | Default        | Meaning                           |
|---------------|----------------|-----------------------------------|
| `SUMO_BINARY` | `sumo-gui`     | `sumo` runs without a window      |
| `SIM_SPEED`   | `1`            | simulated seconds per real second |
| `NET_FILE`    | `NETWORK_FILE` | network to load                   |

```bash
SIM_SPEED=10 python main.py                    # Linux / macOS
$env:SIM_SPEED=10; python main.py              # Windows PowerShell
```

Ordering hours and time zone (`Asia/Kolkata`) are in `config/constants.py`.

## Structure

```
main.py                  commands
config/                  settings you edit
  settings.py            paths and environment variables
  constants.py           opening hours, handover time, buffer, colours
  vehicles.py            vehicle types and quantity rules
  warehouses/            saved warehouses, one JSON per network
  gui_settings.xml       SUMO window settings
app/
  models.py              Order, Warehouse, Job, Hub, ...
  config_loader.py       checks the configuration at start
  services/              business logic
  simulation/            everything that uses TraCI
  cli/                   input, output, main loop
tools/pick_warehouse.py  warehouse creation on the map
network/                 your .net.xml
docs/                    documentation
```

## Documentation

- [User guide](docs/USER_GUIDE.md)
- [Configuration](docs/CONFIGURATION.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Functional guide](docs/FUNCTIONAL_GUIDE.md)

## Limits

Orders are kept in memory and lost on exit. Travel time estimates ignore traffic.
