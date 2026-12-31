"""Console app for delivery orders with a limited fleet, simulated in SUMO.

Flow for each order:
    1. Check that ordering is open (8:00 AM to 10:00 PM IST).
    2. Ask for the customer, address, item and quantity.
    3. Ask for the delivery latitude and longitude.
    4. Choose a vehicle type from the quantity and mark the customer.
    5. Pick the warehouse that can deliver earliest.
    6. Reserve the vehicle there that is free first. If all are out, the
       order waits for the first one to return.
    7. Drive to the customer, hand over the parcel and drive back.

Threads:
    keyboard thread  take_orders: reads input, never calls TraCI.
    main thread      main: books orders, steps the simulation and follows
                     the vehicles.
    They communicate through queues: "requests" carries orders to the main
    thread and a new "reply" queue carries each answer back.

Modules used:
    sumo_handler.py  everything on the map and every route
    fleet.py         which vehicle is free, and when

Module constants:
    IST_TZ      India time zone used for all clock times.
    START_TIME  Orders open at this time (included).
    END_TIME    Orders close at this time (excluded).
    SPEED       Simulated seconds per real second, from the SIM_SPEED
                environment variable (default 1).

Shared dictionaries:
    order  id, customer, address, item, quantity, status; "warehouse" is
           added when booked.
    job    order, hub, customer, vehicle, customer_seconds, trip_seconds;
           start, eta, back (added by Fleet.book); car, at_customer,
           handed_over (added when dispatched).

Order status:
    created -> booked -> out_for_delivery -> delivered or failed
    created -> cannot_deliver

Orders are kept in memory only and are lost when the program exits.

Usage:
    python order_app.py
"""
import os
import queue
import threading
import time as clock
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from fleet import Fleet
from sumo_handler import (DELIVERY_SECONDS, VEHICLES, WAREHOUSES, SumoHandler,
                          traci)

IST_TZ = ZoneInfo("Asia/Kolkata")
START_TIME = time(8, 0)   # orders open at 8:00 AM (24-hour clock)
END_TIME = time(22, 0)    # orders close at 10:00 PM
SPEED = float(os.environ.get("SIM_SPEED", "1"))  # simulated seconds per real second


def ask_text(prompt):
    """Ask until the user enters some text.

    Used for the customer name, address and item.

    Args:
        prompt (str): Message shown to the user.

    Returns:
        str: The entered text without surrounding spaces; never empty.
    """
    while True:
        value = input(prompt).strip()
        if value:
            return value
        print("  This cannot be empty")


def ask_quantity(prompt):
    """Ask until the user enters a whole number greater than zero.

    "isdecimal" rejects text, negative numbers and decimals such as 2.5.

    Args:
        prompt (str): Message shown to the user.

    Returns:
        int: The quantity, 1 or more.
    """
    while True:
        value = input(prompt).strip()
        if value.isdecimal() and int(value) > 0:
            return int(value)
        print("  Please enter a whole number above 0")


def ask_location(prompt):
    """Ask until the user enters a latitude and longitude on one line.

    The values are separated by a space. A comma is also accepted, so a
    pair copied from a map works.

    Args:
        prompt (str): Message shown to the user.

    Returns:
        tuple: (lat, lon) as floats.
    """
    while True:
        parts = input(prompt).replace(",", " ").split()
        try:
            lat, lon = map(float, parts)   # fails unless there are two numbers
        except ValueError:
            print("  Enter latitude and longitude, e.g. 23.107635 72.596646")
            continue
        if -90 <= lat <= 90 and -180 <= lon <= 180:
            return lat, lon
        print("  Latitude must be -90 to 90, longitude -180 to 180")


def ordering_open():
    """Check whether orders can be created right now.

    Uses the current time in India (IST), whatever the computer's own
    time zone is, and real clock time even when SIM_SPEED is not 1.
    The window includes START_TIME and excludes END_TIME.

    Returns:
        bool: True if ordering is open. Otherwise False, after printing
            the current time and the opening hours.
    """
    now = datetime.now(IST_TZ)
    if START_TIME <= now.time() < END_TIME:
        return True
    print(f"\nCurrent IST time: {now.strftime('%I:%M %p')}")
    print(f"Orders can be created only from {START_TIME.strftime('%I:%M %p')} "
          f"to {END_TIME.strftime('%I:%M %p')} IST.")
    return False


def create_order(order_id):
    """Collect the details of a new order from the user.

    The ordering hours are checked before asking and again afterwards,
    so an order finished after closing time is rejected.

    Args:
        order_id (int): Number to give the new order.

    Returns:
        dict: The order with the keys "id", "customer", "address",
            "item", "quantity" and "status" (set to "created").
        None: If ordering is closed.
    """
    if not ordering_open():
        return None

    print(f"Current IST Time: {datetime.now(IST_TZ).strftime('%I:%M:%S %p')}")
    print(f"\n--- Create order #{order_id} ---")
    order = {
        "id": order_id,
        "customer": ask_text("Customer name : "),
        "address": ask_text("Address       : "),
        "item": ask_text("Item          : "),
        "quantity": ask_quantity("Quantity      : "),
        "status": "created",
    }
    # check again: the time may have passed 10 PM while typing
    return order if ordering_open() else None



def take_orders(requests):
    """Read orders from the keyboard. Runs in its own thread.

    "input" blocks the thread that calls it, so reading here lets the main
    thread keep the vehicles moving. This function never calls TraCI.

    For each order it creates a "reply" queue, puts
    (order, lat, lon, reply) on "requests" and waits for the answer:
        True   the order was handled; offer to create another one.
        False  no usable road near the location; ask for it again.

    None is always put on "requests" at the end, even after an end of
    input, to tell the main thread that no more orders will come.

    Args:
        requests (queue.Queue): Queue read by the main thread.
    """
    order_id = 1
    try:
        while True:
            order = create_order(order_id)
            if order is None:
                break
            while True:
                print("\n--- Delivery location ---")
                lat, lon = ask_location("Lat Lon       : ")
                reply = queue.Queue()
                requests.put((order, lat, lon, reply))
                if reply.get():       # False means: ask the location again
                    break
            order_id += 1
            if input("\nCreate another order? (y/n): ").strip().lower() != "y":
                break
    except EOFError:
        pass
    finally:
        requests.put(None)

def show(moment):
    """Format a time for printing, such as "05:43:00 PM".

    Args:
        moment (datetime): Time to format.

    Returns:
        str: The formatted time.
    """
    return moment.strftime("%I:%M:%S %p")


def drive_seconds(sumo, edges, start_pos, end_pos, vehicle):
    """Estimate the driving time along a route.

    For each edge, time = distance / speed, where speed is the lower of
    the road's limit and the vehicle's top speed. Only the driven part of
    the first and last edges is counted. The total is multiplied by 1.2
    to allow for junctions, speeding up and braking. Traffic is ignored.

    Args:
        sumo (SumoHandler): Gives access to the network.
        edges (list): Edge IDs of the route, in driving order.
        start_pos (float): Starting position on the first edge, in metres.
        end_pos (float): Final position on the last edge, in metres.
        vehicle (str): Vehicle type name, a key of VEHICLES.

    Returns:
        float: Estimated seconds.
    """
    total = 0.0
    for index, edge_id in enumerate(edges):
        edge = sumo.net.getEdge(edge_id)
        distance = edge.getLength()
        if index == len(edges) - 1:
            distance = end_pos
        if index == 0:
            distance -= start_pos
        total += distance / min(edge.getSpeed(), VEHICLES[vehicle]["speed"])
    return total * 1.2


def book_order(order, lat, lon, sumo, fleet, now):
    """Choose the warehouse that can deliver earliest and reserve a vehicle.

    For every warehouse that owns the vehicle type and has a route there
    and back:
        delivery time = when its first vehicle is free
                        + driving time to the customer + handover time
    The warehouse with the earliest delivery time wins. If two are equal,
    the one with the shorter drive wins.

    Runs in the main thread because it calls TraCI. Nothing is dispatched
    here; update_deliveries does that.

    Args:
        order (dict): The order. "status" becomes "booked" (and "warehouse"
            is added) or "cannot_deliver".
        lat (float): Delivery latitude.
        lon (float): Delivery longitude.
        sumo (SumoHandler): Started handler.
        fleet (Fleet): Vehicle schedule; the job is added to it.
        now (datetime): Current simulation clock time.

    Returns:
        bool: False if the location must be entered again. True otherwise,
            including when no warehouse can deliver.
    """
    vehicle = select_vehicle(order)
    label = f"{order['customer']}, {order['address']}"
    customer = sumo.show_location(f"order_{order['id']}", label, lat, lon, vehicle)
    if customer is None:
        return False

    print(f"\nOrder #{order['id']}: comparing warehouses")
    
    best = None  # the job with the earliest delivery so far
    for name, w_lat, w_lon in WAREHOUSES:
        owned = fleet.vehicles.get(name, {}).get(vehicle)
        if not owned:
            continue
        road = sumo.nearest_road(w_lat, w_lon, vehicle)
        if road is None:
            continue
        go = sumo.route_between(road, customer, vehicle)
        back = sumo.route_between(customer, road, vehicle)
        if not go or not back:
            continue

        distance = sumo.route_length(go, road["pos"], customer["pos"])
        out = drive_seconds(sumo, go, road["pos"], customer["pos"], vehicle)
        home = drive_seconds(sumo, back, customer["pos"], road["pos"], vehicle)

        start = min(v.available_from(now) for v in owned)
        eta = start + timedelta(seconds=out + DELIVERY_SECONDS)
        print(f"  {name}: {distance:.0f} m, free at {show(start)}, "
              f"delivery by {show(eta)}")

        # compare delivery time first, then distance
        if best is None or (eta, distance) < (best["expected"], best["hub"]["distance"]):
            
            hub = {"name": name,
                   "road": road,
                   "distance": distance,
                   "go": go, "back": back
                }
            
            best = {"order": order,
                    "hub": hub,
                    "customer": customer,
                    "vehicle": vehicle,
                    "expected": eta,
                    "customer_seconds": out + DELIVERY_SECONDS,
                    "trip_seconds": out + DELIVERY_SECONDS + home
                }

    if best is None:
        order["status"] = "cannot_deliver"
        print(f"No warehouse can deliver here by {vehicle}.")
        return True

    job, name = best, best["hub"]["name"]
    chosen = fleet.book(job, name, vehicle, now)

    order.update(warehouse=name, status="booked")
    print(f"Chosen: {name}")
    wait = (job["start"] - now).total_seconds()
    if wait > 0:
        print(f"  {chosen.name} is free first, at {show(job['start'])}")
        print(f"  Waiting time : {wait / 60:.1f} minutes")
    else:
        print(f"  {chosen.name} leaves now")
    print(f"  Delivery by  : {show(job['eta'])}")
    print(f"  Vehicle back : {show(job['back'])}")
    return True


def update_deliveries(sumo, fleet, now):
    """Follow vehicles on the road and send out waiting jobs.

    Call it after every simulation step. For every vehicle in the fleet:
        1. If its vehicle has arrived home, mark the order "delivered" (or
           "failed" if there was no handover) and free the vehicle.
        2. While on the road, "at_customer" is set when it is stopped, and
           "handed_over" when it starts moving again after that.
        3. If it is free and has a waiting job, dispatch it. The vehicle
           parks off the lane at the customer.

    Args:
        sumo (SumoHandler): Used to dispatch vehicles.
        fleet (Fleet): Vehicle schedule, updated in place.
        now (datetime): Current simulation clock time.

    Returns:
        None
    """
    arrived = traci.simulation.getArrivedIDList()
    running = traci.vehicle.getIDList()

    for vehicle in fleet.all():
        job = vehicle.current
        if job:
            car, order = job["car"], job["order"]
            if car in arrived:
                order["status"] = "delivered" if job["handed_over"] else "failed"
                fleet.returned(vehicle, now)
                print(f"\n[{show(now)}] {vehicle.name} is back, order #{order['id']}: "
                      f"{order['status']}")
            elif car in running:
                stopped = traci.vehicle.isStopped(car)
                if stopped:
                    job["at_customer"] = True
                elif job["at_customer"] and not job["handed_over"]:
                    job["handed_over"] = True
                    print(f"\n[{show(now)}] Order #{order['id']} handed to "
                          f"{order['customer']}")

        job = fleet.start_next(vehicle)
        if job:
            order = job["order"]
            job["car"] = sumo.dispatch(order["id"], job["hub"], job["customer"],
                                       job["vehicle"], parking=True)
            job["at_customer"] = job["handed_over"] = False
            order["status"] = "out_for_delivery"
            print(f"\n[{show(now)}] {vehicle.name} left with order #{order['id']}")


def select_vehicle(order):
    """Choose the delivery vehicle type from the order quantity.

        1 to 9      two_wheeler
        10 to 19    van
        20 or more  truck

    Car and bicycle are never chosen by this rule.

    Args:
        order (dict): Order containing a positive "quantity".

    Returns:
        str: Vehicle type name, a key of VEHICLES.
    """
    quantity = order["quantity"]
    
    if 1<= quantity < 10:
        return "two_wheeler"
    
    elif 10<= quantity < 20:
        return "van"
    
    else :
        return "truck"

def main():
    """Run the simulation and accept orders at the same time.

    Setup:
        Create the handler, fleet and request queue, start SUMO and start
        the keyboard thread. The thread is a daemon, so it does not stop
        the program from exiting.

    Each loop turn:
        1. Book every queued order and send the answer back.
        2. Advance the simulation by one step.
        3. Update the deliveries.
        4. Sleep so that a step takes 1 / SPEED real seconds.

    "now" is the start time plus the simulated seconds, so estimates and
    the simulation share one clock. The loop ends when no more orders will
    come, the queue is empty and every vehicle is back.

    Ctrl+C or closing the SUMO window also ends the program. The SUMO
    connection is closed in every case.
    """
    sumo = SumoHandler()
    fleet = Fleet()
    requests = queue.Queue()
    try:
        sumo.start()  # open the map with the warehouses
        started_at = datetime.now(IST_TZ)
        first_step = traci.simulation.getTime()
        threading.Thread(target=take_orders, args=(requests,), daemon=True).start()

        accepting = True
        while accepting or fleet.busy() or not requests.empty():
            tick = clock.monotonic()
            now = started_at + timedelta(seconds=traci.simulation.getTime() - first_step)

            while not requests.empty():
                request = requests.get()
                if request is None:
                    accepting = False
                    continue
                order, lat, lon, reply = request
                accepted = book_order(order, lat, lon, sumo, fleet, now)
                update_deliveries(sumo, fleet, now)  # leave at once if free
                reply.put(accepted)

            traci.simulationStep()
            now = started_at + timedelta(seconds=traci.simulation.getTime() - first_step)
            update_deliveries(sumo, fleet, now)

            # one simulation second takes 1 / SPEED real seconds
            clock.sleep(max(0.0, 0.5 / SPEED - (clock.monotonic() - tick)))

        input("\nAll vehicles are back. Press Enter to close.")
    except (KeyboardInterrupt, EOFError):
        print()
    except traci.exceptions.FatalTraCIError:
        print("SUMO window was closed.")
    finally:
        sumo.close()


if __name__ == "__main__":
    main()