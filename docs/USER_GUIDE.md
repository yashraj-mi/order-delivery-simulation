# User guide

## Placing an order

1. Start the app with `python main.py`. The map opens with warehouses as blue squares.
2. Enter customer name, address, item and quantity.
3. Enter the delivery latitude and longitude, e.g. `23.107635 72.596646`.
   The customer appears as a red circle.
4. The app compares warehouses, prints the delivery time and sends the vehicle.
5. Answer `y` to create another order. Vehicles keep moving while you type.

With `n`, the app waits until every vehicle is back, then asks you to press Enter.

Orders are accepted from 8:00 AM to 10:00 PM IST, whatever your computer's time zone.
The hours use the real clock even when `SIM_SPEED` is not 1.

## Order status

`created -> booked -> out_for_delivery -> delivered` or `failed`,
or `created -> cannot_deliver` when no warehouse can reach the location.

## Warehouse picker

```bash
python tools/pick_warehouse.py            # reads the clipboard automatically
python tools/pick_warehouse.py --manual   # you paste each position
python tools/pick_warehouse.py --net other.net.xml
```

For each point it shows the distance to the nearest road per vehicle type, asks
for an id and vehicle counts, and prints a config block. Press `Ctrl+C` to finish;
all new blocks are printed again. It does not edit any file.

## Troubleshooting

| Problem | Fix |
|---|---|
| `Network file not found` | Copy your network into `network/` (see `network/README.md`) |
| `no geo-coordinates` | Rebuild the network from OpenStreetMap |
| "No usable road" | The point is over 200 m from a road, or outside the map |
| Picker says the clipboard cannot be read | Paste manually. On Linux, install `python3-tk` for auto-detect |
| Window does not open | Check `SUMO_HOME`, or reinstall with `pip install -r requirements.txt` |
