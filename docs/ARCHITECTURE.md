# Architecture

## Layers

```
cli  ──►  services  ──►  simulation  ──►  SUMO
             │                │
             └──── models ────┘        config is read by all layers
```

| Module | Responsibility |
|---|---|
| `services/booking_service.py` | compare warehouses, reserve a vehicle |
| `services/delivery_service.py` | dispatch jobs, follow vehicles, set order status |
| `services/fleet.py` | which vehicle is free, and when (no SUMO) |
| `services/vehicle_selector.py` | quantity to vehicle type |
| `services/ordering_hours.py` | opening hours |
| `simulation/sumo_client.py` | SUMO process, vehicle types, dispatch |
| `simulation/routing.py` | nearest road, routes, distance and time |
| `simulation/map_view.py` | markers and zoom |
| `warehouse_store.py` | load and save warehouses per network |
| `cli/` | prompts, printing, keyboard thread, main loop |

Only `simulation/` (and the picker tool) imports `traci`. Services receive the
Services return results; only `cli/` prints.

## Threads

- **Keyboard thread** reads input and never calls TraCI.
- **Main thread** books orders, steps SUMO and follows vehicles.

An order goes to the main thread on a `requests` queue; a per-request `reply`
queue returns whether the location was usable.

## Flow of one order

1. `select_vehicle` picks the type from the quantity.
2. `Router.nearest_road` snaps the customer to a road.
3. For each warehouse: delivery time = first free vehicle + drive + handover.
   The earliest wins; a tie goes to the shorter drive.
4. `Fleet.book` queues the job on the vehicle that is free first.
5. `DeliveryService.update` (after every step) dispatches it, detects the
   handover (stopped, then moving) and the return.

## Time

One simulation step is one second. The app clock is the start time plus the
simulated seconds, so estimates and the simulation share one clock. A step
takes `1 / SIM_SPEED` real seconds.
