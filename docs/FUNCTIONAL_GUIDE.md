# Delivery Management: Functional Guide

What happens for each action, which functions run, who calls them and why.

> The diagrams are written in Mermaid. They render on GitHub, GitLab, and in VS Code
> with a Mermaid preview extension.

## Contents

1. [Big picture](#1-big-picture)
2. [Start the app](#2-start-the-app)
3. [Create an order](#3-create-an-order)
4. [Book a delivery](#4-book-a-delivery)
5. [Compare one warehouse and build the route](#5-compare-one-warehouse-and-build-the-route)
6. [Reserve a vehicle](#6-reserve-a-vehicle)
7. [Drive, hand over and return](#7-drive-hand-over-and-return)
8. [Order and vehicle states](#8-order-and-vehicle-states)
9. [Stop the app](#9-stop-the-app)
10. [Pick a warehouse](#10-pick-a-warehouse)
11. [All possible outcomes](#11-all-possible-outcomes)
12. [Function reference](#12-function-reference)

---

## 1. Big picture

```mermaid
flowchart TD
    U([User]) --> CLI["cli: order_input, prompts, output"]
    CLI -- "requests queue" --> RUN["cli/runner.main"]
    RUN -- "reply queue" --> CLI
    RUN --> BOOK["BookingService"]
    RUN --> DEL["DeliveryService"]
    BOOK --> FLEET["Fleet"]
    DEL --> FLEET
    BOOK --> ROUTER["Router"]
    BOOK --> MAP["MapView"]
    DEL --> CLIENT["SumoClient"]
    ROUTER --> SUMO[("SUMO via TraCI")]
    MAP --> SUMO
    CLIENT --> SUMO
```

Two threads run at the same time:

| Thread | Runs | Rule |
|---|---|---|
| Keyboard | `take_orders` | reads input, never calls TraCI |
| Main | `runner.main` loop | the only thread that calls TraCI |

This is why vehicles keep moving while the user is typing.

---

## 2. Start the app

Action: `python main.py`

```mermaid
sequenceDiagram
    participant M as main.py
    participant R as runner.main
    participant C as config_loader
    participant S as SumoClient
    participant V as MapView
    participant K as Keyboard thread
    M->>R: main()
    R->>C: load_warehouses()
    C-->>R: list of Warehouse
    R->>S: load_network(NET_FILE)
    S-->>R: network
    Note over R: create SumoClient, MapView, Router, Fleet and the two services
    R->>S: start()
    R->>S: define_vehicle_types()
    loop each warehouse
        R->>V: add_warehouse()
    end
    R->>S: step()
    R->>K: start thread take_orders(requests)
    loop while orders can come or vehicles are busy
        R->>R: book queued orders, step, update deliveries, sleep
    end
```

The app stops before the window opens if:

| Problem | Raised by |
|---|---|
| `SIM_SPEED` is 0 or less | `runner.main` |
| Wrong warehouse or vehicle config | `load_warehouses` |
| Network file missing or without geo-coordinates | `load_network` |

---

## 3. Create an order

Action: the user types the order details.

```mermaid
flowchart TD
    A["take_orders"] --> B["create_order"]
    B --> C{"_check_open"}
    C -- closed --> X["print_closed, return None"]
    C -- open --> D["ask_text: name, address, item"]
    D --> E["ask_int: quantity"]
    E --> F{"_check_open again"}
    F -- closed --> X
    F -- open --> G["ask_location"]
    G --> H["put order on requests, wait for reply"]
    H --> I{"reply"}
    I -- "False: no road" --> G
    I -- True --> J{"Create another order?"}
    J -- y --> B
    J -- other --> K["put None on requests"]
    X --> K
```

- `_check_open` calls `ordering_hours.now_local` and `ordering_hours.is_open`.
- It runs twice because closing time may pass while the user types.
- The `ask_*` functions repeat the question until the input is valid.

---

## 4. Book a delivery

Action: the main thread receives an order from the queue.

```mermaid
sequenceDiagram
    participant R as runner.main
    participant B as BookingService
    participant Q as Router
    participant V as MapView
    participant F as Fleet
    participant D as DeliveryService
    R->>B: book(order, lat, lon, now)
    B->>B: select_vehicle(quantity)
    B->>Q: nearest_road(customer)
    alt no road in range
        B-->>R: location_ok = False
    else road found
        B->>V: add_customer()
        loop each warehouse
            B->>B: _offer()
        end
        alt no warehouse can deliver
            B-->>R: job = None, status cannot_deliver
        else earliest delivery found
            B->>F: book(job, warehouse, type, now)
            F-->>B: vehicle
            B-->>R: BookingResult, status booked
        end
    end
    R->>R: print_booking()
    R->>D: update(now)
    Note over D: a free vehicle leaves at once
    R->>R: print_events(), then reply.put(location_ok)
```

**Vehicle choice** (`select_vehicle`): 1-9 `two_wheeler`, 10-19 `van`, 20 or more `truck`.

**Warehouse choice:** earliest delivery time. If two are equal, the shorter drive.

---

## 5. Compare one warehouse and build the route

`BookingService._offer` runs once per warehouse.

```mermaid
flowchart TD
    A["_offer"] --> B{"Fleet.of: owns this type?"}
    B -- no --> N["return None"]
    B -- yes --> C{"Router.nearest_road: road near warehouse?"}
    C -- no --> N
    C -- yes --> D["Router.route_between: go and back"]
    D --> E{"both routes exist?"}
    E -- no --> N
    E -- yes --> F["Router.route_length: distance"]
    F --> G["Router.drive_seconds: go and back"]
    G --> H["FleetVehicle.available_from: earliest free vehicle"]
    H --> I["return Quote and Job"]
```

`Router.route_between` handles one special case:

```mermaid
flowchart TD
    A["route_between(start, end)"] --> B{"same edge and end is not ahead?"}
    B -- no --> C["findRoute from start to end"]
    B -- yes --> D["try each outgoing road and loop back"]
    D --> E["take the shortest loop"]
```

A vehicle cannot reverse, so a customer just behind the warehouse needs a loop.

---

## 6. Reserve a vehicle

`Fleet.book` picks the vehicle that is free first.

```mermaid
flowchart TD
    A["Fleet.book"] --> B["available_from for each vehicle of this type"]
    B --> C{"idle with no waiting job?"}
    C -- yes --> D["free now"]
    C -- no --> E["free at free_at, at least 1 s from now"]
    D --> F["choose the earliest"]
    E --> F
    F --> G["set job start, eta and back"]
    G --> H["vehicle.free_at = job.back"]
    H --> I["append job to vehicle.jobs"]
```

If all vehicles are out, the order waits in that vehicle's queue.

---

## 7. Drive, hand over and return

`DeliveryService.update` runs after every simulation step, and once right after a booking.

```mermaid
flowchart TD
    A["update(now)"] --> B["arrived_ids and running_ids"]
    B --> C["for each vehicle in Fleet.all"]
    C --> D{"has a current job?"}
    D -- yes --> E{"car has arrived home?"}
    E -- yes --> F["status delivered or failed, Fleet.returned"]
    E -- no --> G{"is_stopped?"}
    G -- yes --> H["at_customer = True"]
    G -- "no, was at customer" --> I["handed_over = True"]
    D -- no --> J["Fleet.start_next"]
    F --> J
    H --> J
    I --> J
    J -- "job waiting and vehicle free" --> K["SumoClient.dispatch, status out_for_delivery"]
```

`SumoClient.dispatch` creates the route (go + back), adds the vehicle, sets its
colour and adds a stop of `DELIVERY_SECONDS` at the customer. The vehicle parks
beside the lane so others can pass.

`Fleet.returned` recalculates `free_at` from the real return time, so later
estimates correct themselves.

---

## 8. Order and vehicle states

Order status:

```mermaid
stateDiagram-v2
    [*] --> created
    created --> booked: warehouse chosen
    created --> cannot_deliver: no warehouse can reach
    booked --> out_for_delivery: vehicle dispatched
    out_for_delivery --> delivered: returned after handover
    out_for_delivery --> failed: returned without handover
    cannot_deliver --> [*]
    delivered --> [*]
    failed --> [*]
```

One vehicle:

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Booked: Fleet.book
    Booked --> Driving: start_next and dispatch
    Driving --> AtCustomer: is_stopped
    AtCustomer --> Returning: moves again
    Returning --> Idle: arrived and no job waiting
    Returning --> Booked: arrived and a job is waiting
```

---

## 9. Stop the app

```mermaid
flowchart TD
    A["User answers n, input ends, or ordering is closed"] --> B["None put on requests"]
    B --> C["loop continues until Fleet.busy is False"]
    C --> D["Press Enter to close"]
    D --> Z["SumoClient.close"]
    E["Ctrl+C"] --> Z
    F["SUMO window closed"] --> G["SimulationClosed caught"]
    G --> Z
```

Orders are kept in memory, so they are lost when the app exits.

---

## 10. Pick a warehouse

Action: `python tools/pick_warehouse.py`

```mermaid
flowchart TD
    A["main: load_network, SumoClient.start"] --> B["load_warehouses, show them with add_warehouse"]
    B --> C["wait_for_point: clipboard or pasted text"]
    C --> D["parse_pair"]
    D --> E{"as_lat_lon: inside the map?"}
    E -- no --> C
    E -- yes --> F["Router.nearest_road for each vehicle type"]
    F --> G{"any road nearby?"}
    G -- no --> C
    G -- yes --> H{"Use this location?"}
    H -- n --> C
    H -- yes --> I["next_id, ask id, ask_int for each count"]
    I --> J["add_warehouse, format_block, print"]
    J --> C
    C -- "Ctrl+C or window closed" --> K["close, print all blocks"]
```

`open_clipboard` and `read_clipboard` read the copied position. With `--manual`,
or when the clipboard cannot be opened, the user pastes it instead.
The tool prints blocks only. It does not edit `config/warehouses.py`.

---

## 11. All possible outcomes

| Action or situation | Result | Handled by |
|---|---|---|
| Order before 8 AM or from 10 PM IST | message, no more orders | `_check_open` |
| Empty name, address or item | asked again | `ask_text` |
| Quantity not a whole number above 0 | asked again | `ask_int` |
| Latitude/longitude invalid | asked again | `ask_location` |
| No road near the customer | location asked again | `BookingService.book` |
| No warehouse owns the type or has a route | `cannot_deliver` | `BookingService.book` |
| Vehicle free | leaves at once | `DeliveryService.update` |
| All vehicles of that type out | order waits, waiting time shown | `Fleet.book` |
| Customer behind the warehouse on the same road | vehicle loops around | `Router.route_between` |
| Vehicle returns without handover | `failed` | `DeliveryService.update` |
| Warehouse outside the map | warning, not marked | `runner.main` |
| Ctrl+C or window closed | SUMO connection closed | `runner.main` |

---

## 12. Function reference

### Entry point and main loop

| Function | File | Called by | Why |
|---|---|---|---|
| `main` | `app/cli/runner.py` | `main.py` | builds the parts and runs the loop |
| `sim_now` | `app/cli/runner.py` | `runner.main` | clock time matching the simulation |

### Input and output

| Function | File | Called by | Why |
|---|---|---|---|
| `take_orders` | `app/cli/order_input.py` | keyboard thread | reads orders and sends them to the main thread |
| `create_order` | `app/cli/order_input.py` | `take_orders` | collects one order |
| `_check_open` | `app/cli/order_input.py` | `create_order` | blocks orders outside opening hours |
| `ask_text` | `app/cli/prompts.py` | `create_order` | non-empty text |
| `ask_int` | `app/cli/prompts.py` | `create_order`, picker `main` | valid whole number |
| `ask_location` | `app/cli/prompts.py` | `take_orders` | valid latitude and longitude |
| `clock_text` | `app/cli/output.py` | `print_booking`, `print_events` | formats a time |
| `print_closed` | `app/cli/output.py` | `_check_open` | shows opening hours |
| `print_booking` | `app/cli/output.py` | `runner.main` | shows quotes and the choice |
| `print_events` | `app/cli/output.py` | `runner.main` | shows left, handed over, back |

### Services

| Function | File | Called by | Why |
|---|---|---|---|
| `BookingService.book` | `services/booking_service.py` | `runner.main` | chooses the warehouse and reserves |
| `BookingService._offer` | `services/booking_service.py` | `book` | what one warehouse can promise |
| `DeliveryService.update` | `services/delivery_service.py` | `runner.main` | follows and dispatches vehicles |
| `select_vehicle` | `services/vehicle_selector.py` | `book` | quantity to vehicle type |
| `now_local` | `services/ordering_hours.py` | `_check_open`, `create_order`, `is_open`, `runner.main` | current IST time |
| `is_open` | `services/ordering_hours.py` | `_check_open` | inside opening hours? |
| `FleetVehicle.available_from` | `services/fleet.py` | `Fleet.book`, `_offer` | when a vehicle can start |
| `Fleet.of` | `services/fleet.py` | `_offer`, `Fleet.book` | vehicles of one type at a warehouse |
| `Fleet.book` | `services/fleet.py` | `BookingService.book` | queues the job |
| `Fleet.all` | `services/fleet.py` | `update`, `Fleet.busy` | every vehicle |
| `Fleet.start_next` | `services/fleet.py` | `update` | next waiting job |
| `Fleet.returned` | `services/fleet.py` | `update` | frees the vehicle |
| `Fleet.busy` | `services/fleet.py` | `runner.main` | keeps the loop running |

### Simulation (TraCI)

| Function | File | Called by | Why |
|---|---|---|---|
| `load_network` | `simulation/sumo_client.py` | `runner.main`, picker | reads and checks the map |
| `SumoClient.has_window` | `simulation/sumo_client.py` | `start`, `runner.main` | GUI or headless |
| `SumoClient.start` | `simulation/sumo_client.py` | `runner.main`, picker | opens SUMO |
| `SumoClient.close` | `simulation/sumo_client.py` | `runner.main`, picker | closes SUMO |
| `SumoClient.define_vehicle_types` | `simulation/sumo_client.py` | `runner.main`, picker | creates types from config |
| `SumoClient.step` | `simulation/sumo_client.py` | `runner.main`, picker | advances 1 second |
| `SumoClient.time` | `simulation/sumo_client.py` | `runner.main`, `sim_now` | simulated seconds |
| `SumoClient.arrived_ids` | `simulation/sumo_client.py` | `update` | vehicles that finished |
| `SumoClient.running_ids` | `simulation/sumo_client.py` | `update` | vehicles on the road |
| `SumoClient.is_stopped` | `simulation/sumo_client.py` | `update` | detects the handover |
| `SumoClient.dispatch` | `simulation/sumo_client.py` | `update` | starts a round trip |
| `Router.nearest_road` | `simulation/routing.py` | `book`, `_offer`, picker | latitude/longitude to road |
| `Router.route_between` | `simulation/routing.py` | `_offer` | edges to drive |
| `Router.route_length` | `simulation/routing.py` | `_offer` | distance in metres |
| `Router.drive_seconds` | `simulation/routing.py` | `_offer` | estimated time |
| `MapView.add_warehouse` | `simulation/map_view.py` | `runner.main`, picker | blue square |
| `MapView.add_customer` | `simulation/map_view.py` | `BookingService.book` | red circle |
| `MapView.contains` | `simulation/map_view.py` | `_add_marker`, `as_lat_lon` | inside the map? |
| `MapView.fit` | `simulation/map_view.py` | `_add_marker` | zooms to all markers |
| `MapView._add_marker` | `simulation/map_view.py` | `add_warehouse`, `add_customer` | draws a marker |

### Configuration

| Function | File | Called by | Why |
|---|---|---|---|
| `load_warehouses` | `app/config_loader.py` | `runner.main`, picker | checks and loads config |

### Warehouse picker (`tools/pick_warehouse.py`)

| Function | Called by | Why |
|---|---|---|
| `main` | command line | runs the picker |
| `open_clipboard` | `main` | prepares clipboard reading |
| `read_clipboard` | `main`, `wait_for_point` | gets the copied text |
| `wait_for_point` | `main` | waits for the next position |
| `parse_pair` | `wait_for_point` | text to two numbers |
| `as_lat_lon` | `main` | fixes the order, rejects outside points |
| `next_id` | `main` | suggests an unused warehouse id |
| `format_block` | `main` | builds the config text |

Constructors (`__init__`) are left out. They only store the objects each class needs.