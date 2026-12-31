# Configuration

All files are in `config/`. Restart the app after a change.

## Network (settings.py)

`NETWORK_FILE` is the network to load, relative to the project folder or a full
path. `NET_FILE` or `--net` overrides it.

## warehouses/<network name>.json

Written by `python main.py add-warehouse`. It can also be edited by hand.

```json
[
  {"id": "warehouse_1", "lat": 23.1064, "lon": 72.6008,
   "fleet": {"two_wheeler": 2, "van": 1}}
]
```

A type that is missing or 0 is never sent from that warehouse.

## vehicles.py

`VEHICLES` defines each type:

| Key | Meaning |
|---|---|
| `vclass` | SUMO vehicle class; decides which roads are allowed |
| `shape` | how it is drawn |
| `length`, `width` | metres |
| `speed` | top speed in m/s |
| `color` | red, green, blue, opacity (0-255) |

`QUANTITY_RULES` and `LARGE_ORDER_VEHICLE` choose the type:
1-9 `two_wheeler`, 10-19 `van`, 20 or more `truck`.
`car` and `bicycle` are defined but not chosen unless you add them to the rules.

To add a type: add it to `VEHICLES`, use it in a rule, and give warehouses a count.

## constants.py

| Name | Default | Meaning |
|---|---|---|
| `TIMEZONE` | Asia/Kolkata | zone for all clock times |
| `START_TIME`, `END_TIME` | 08:00, 22:00 | ordering hours (end excluded) |
| `DELIVERY_SECONDS` | 45 | handover time |
| `TRAFFIC_BUFFER` | 1.2 | multiplier on driving time |
| `ROAD_SEARCH_RADIUS` | 200 | metres from a point to a road |

## Other settings (settings.py)

File paths and the `SUMO_BINARY`, `SIM_SPEED` and `NET_FILE` environment variables.
