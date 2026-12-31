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

Then copy your `chandkheda.net.xml` into `network/`.

## Run

```bash
python main.py
```

| Variable      | Default                        | Meaning                                  |
|---------------|--------------------------------|------------------------------------------|
| `SUMO_BINARY` | `sumo-gui`                     | `sumo` runs without a window             |
| `SIM_SPEED`   | `1`                            | simulated seconds per real second        |
| `NET_FILE`    | `network/chandkheda.net.xml`   | network to load                          |

```bash
SIM_SPEED=10 python main.py                    # Linux / macOS
$env:SIM_SPEED=10; python main.py              # Windows PowerShell
```

## Add a warehouse

```bash
python tools/pick_warehouse.py
```

Right-click the spot on the map, choose **Copy cursor geo-position to clipboard**,
answer the questions and paste the printed block into `config/warehouses.py`.


## Structure

```
main.py                  entry point
config/                  settings you edit
  settings.py            paths and environment variables
  constants.py           opening hours, handover time, buffer, colours
  vehicles.py            vehicle types and quantity rules
  warehouses.py          warehouse locations and fleet sizes
  gui_settings.xml       SUMO window settings
app/
  models.py              Order, Warehouse, Job, Hub, ...
  config_loader.py       checks the configuration at start
  services/              business logic
  simulation/            everything that uses TraCI
  cli/                   input, output, main loop
tools/pick_warehouse.py  warehouse location picker
network/                 your .net.xml
docs/                    documentation
```

## Documentation

- [User guide](docs/USER_GUIDE.md)
- [Configuration](docs/CONFIGURATION.md)
- [Architecture](docs/ARCHITECTURE.md)

## Limits

Orders are kept in memory and lost on exit. Travel time estimates ignore traffic.
