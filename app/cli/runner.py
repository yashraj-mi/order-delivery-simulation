"""Wire the parts together and run the simulation loop.

Threads:
    keyboard thread  take_orders: reads input, never calls TraCI.
    main thread      books orders, steps the simulation, follows vehicles.
"""
import queue
import threading
import time
from datetime import timedelta

from app.cli.order_input import take_orders
from app.cli.output import print_booking, print_events
from app.config_loader import load_warehouses
from app.services import ordering_hours
from app.services.booking_service import BookingService
from app.services.delivery_service import DeliveryService
from app.services.fleet import Fleet
from app.simulation.map_view import MapView
from app.simulation.routing import Router
from app.simulation.sumo_client import SimulationClosed, SumoClient, load_network
from config.settings import SIM_SPEED
from tools.pick_warehouse import pick


def first_run_setup(net_file):
    """Return the warehouses, creating the first one if there is none."""
    warehouses = load_warehouses(net_file)
    if warehouses:
        return warehouses
    print(f"No warehouses yet for {net_file.name}. Create one before taking orders.")
    try:
        answer = input("Create one now? (Y/n): ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        answer = "n"
    if answer != "n":
        pick(net_file)
        warehouses = load_warehouses(net_file)
    if not warehouses:
        raise SystemExit("No warehouse created. Run: python main.py add-warehouse")
    return warehouses


def run(net_file):
    if SIM_SPEED <= 0:
        raise SystemExit("SIM_SPEED must be above 0")
    net = load_network(net_file)
    warehouses = first_run_setup(net_file)

    sumo = SumoClient(net_file)
    map_view = MapView(sumo.has_window)
    fleet = Fleet(warehouses)
    booking = BookingService(warehouses, fleet, Router(net), map_view)
    delivery = DeliveryService(fleet, sumo)
    requests = queue.Queue()

    try:
        sumo.start()
        sumo.define_vehicle_types()
        for w in warehouses:
            if map_view.add_warehouse(w.id, w.lat, w.lon):
                print(f"Marked {w.id}")
            else:
                print(f"WARNING: {w.id} is outside the network, not marked")
        sumo.step()

        started_at = ordering_hours.now_local()
        first_step = sumo.time()

        def sim_now():
            return started_at + timedelta(seconds=sumo.time() - first_step)

        threading.Thread(target=take_orders, args=(requests,), daemon=True).start()

        accepting = True
        while accepting or fleet.busy() or not requests.empty():
            tick = time.monotonic()

            while not requests.empty():
                request = requests.get()
                if request is None:
                    accepting = False
                    continue
                order, lat, lon, reply = request
                now = sim_now()
                result = booking.book(order, lat, lon, now)
                print_booking(order, result, now)
                print_events(delivery.update(now), now)   # leave at once if free
                reply.put(result.location_ok)

            sumo.step()
            print_events(delivery.update(sim_now()), sim_now())

            # one simulation step is 1 second; it takes 1 / SIM_SPEED real seconds
            time.sleep(max(0.0, 1.0 / SIM_SPEED - (time.monotonic() - tick)))

        input("\nAll vehicles are back. Press Enter to close.")
    except (KeyboardInterrupt, EOFError):
        print()
    except SimulationClosed:
        print("SUMO window was closed.")
    finally:
        sumo.close()
