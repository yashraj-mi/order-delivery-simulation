# User guide

## Placing an order

1. Start the app with `python main.py`. The map opens with warehouses as blue squares.
2. Enter customer name, address, item and quantity.
3. Enter the delivery latitude and longitude, e.g. `23.107635 72.596646`.
   The customer appears as a red circle.
4. The app compares warehouses, prints the delivery time and sends the vehicle.
5. Answer `y` to create another order. Vehicles keep moving while you type.

With `n`, the app waits until every vehicle is back, then asks you to press Enter.

Orders are accepted from 8:00 AM to 10:00 PM IST (set in `config/constants.py`), whatever your computer's time zone.
The hours use the real clock even when `SIM_SPEED` is not 1.

## Order status

`created -> booked -> out_for_delivery -> delivered` or `failed`,
or `created -> cannot_deliver` when no warehouse can reach the location.

## Warehouses

On the first run for a network you are asked to create a warehouse. Later:

```bash
python main.py add-warehouse
python main.py list-warehouses
python main.py remove-warehouse warehouse_2
```

For each point the picker shows the distance to the nearest road per vehicle type,
asks for an id and vehicle counts, and saves it. `Ctrl+C` finishes.

## Troubleshooting

| Problem | Fix |
|---|---|
| `Network file not found` | Set `NETWORK_FILE` in `config/settings.py` |
| `no geo-coordinates` | Rebuild the network from OpenStreetMap |
| "No usable road" | The point is over 200 m from a road, or outside the map |
| Picker says the clipboard cannot be read | Paste manually. On Linux, install `python3-tk` for auto-detect |
| Window does not open | Check `SUMO_HOME`, or reinstall with `pip install -r requirements.txt` |
