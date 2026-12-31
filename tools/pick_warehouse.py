"""Create warehouses for the current network and save them.

    python main.py add-warehouse                          # click on the map
    python main.py add-warehouse --manual                 # paste positions
    python main.py add-warehouse --at 23.1064 72.6008     # no window

`python tools/pick_warehouse.py` does the same as the first command.

In the SUMO window: right-click the spot, then choose
"Copy cursor geo-position to clipboard". The tool reads the clipboard.
"""
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import traci  # noqa: E402

from app import warehouse_store  # noqa: E402
from app.cli.prompts import ask_int  # noqa: E402
from app.config_loader import parse_warehouses  # noqa: E402
from app.simulation.map_view import MapView  # noqa: E402
from app.simulation.routing import Router  # noqa: E402
from app.simulation.sumo_client import SimulationClosed, SumoClient, load_network  # noqa: E402
from config.vehicles import DEFAULT_FLEET, VEHICLES  # noqa: E402

PAIR = re.compile(r"\s*(-?\d+(?:\.\d+)?)\s*[, ]\s*(-?\d+(?:\.\d+)?)\s*")


def parse_pair(text):
    """Two numbers from text such as "23.10, 72.60", else None."""
    match = PAIR.fullmatch(text or "")
    return (float(match[1]), float(match[2])) if match else None


def as_lat_lon(pair, contains):
    """Return (lat, lon) inside the network, trying both orders, else None."""
    first, second = pair
    for lat, lon in ((first, second), (second, first)):
        if -90 <= lat <= 90 and -180 <= lon <= 180 and contains(lat, lon):
            return lat, lon
    return None


def next_id(used):
    number = 1
    while f"warehouse_{number}" in used:
        number += 1
    return f"warehouse_{number}"


def open_clipboard():
    """A hidden Tk window used to read the clipboard, or None."""
    try:
        import tkinter
        root = tkinter.Tk()
        root.withdraw()
        return root
    except Exception:   # tkinter missing or no display
        return None


def read_clipboard(root):
    try:
        root.update()
        return root.clipboard_get()
    except Exception:   # empty or non-text clipboard
        return ""


def wait_for_point(clipboard, last_seen):
    """Block until the user supplies a point. Returns (pair, raw text)."""
    if clipboard is None:
        while True:
            text = input("\nPaste the copied geo-position here: ")
            pair = parse_pair(text)
            if pair:
                return pair, text
            print("  Expected two numbers, e.g. 23.106442, 72.600805")
    print("\nWaiting: right-click the map > Copy cursor geo-position to clipboard")
    while True:
        traci.simulation.getTime()   # raises if the SUMO window was closed
        text = read_clipboard(clipboard)
        pair = parse_pair(text)
        if pair and text != last_seen:
            return pair, text
        time.sleep(0.3)


def ask_fleet():
    """Vehicle counts; at least one vehicle is required."""
    while True:
        fleet = {kind: ask_int(f"  {kind} count [{DEFAULT_FLEET.get(kind, 0)}]: ",
                               minimum=0, default=DEFAULT_FLEET.get(kind, 0))
                 for kind in VEHICLES}
        if any(fleet.values()):
            return fleet
        print("  A warehouse needs at least one vehicle")


def create_at(lat, lon, net_file, router, view):
    """Check the point, ask id and fleet, save. Returns True if saved."""
    print(f"\nSelected  lat={lat}  lon={lon}")
    reachable = False
    for kind in VEHICLES:
        road = router.nearest_road(lat, lon, kind)
        if road:
            reachable = True
            print(f"  {kind:<12} road {road.distance_to_road:.0f} m away")
        else:
            print(f"  {kind:<12} NO road nearby")
    if not reachable:
        print("  No vehicle can reach this spot")
        return False
    if input("Use this location? (Y/n): ").strip().lower() == "n":
        return False

    entries = warehouse_store.read(net_file)
    used = {entry["id"] for entry in entries}
    default = next_id(used)
    while True:
        name = input(f"Warehouse id [{default}]: ").strip() or default
        if name not in used and re.fullmatch(r"\w+", name):
            break
        print("  Use a new name with letters, numbers or _ only")

    entries.append({"id": name, "lat": lat, "lon": lon, "fleet": ask_fleet()})
    path = warehouse_store.save(net_file, entries)
    view.add_warehouse(name, lat, lon, label=name)
    print(f"Saved {name} to {path}")
    return True


def pick(net_file, manual=False, at=None):
    """Create one or more warehouses for this network.

    Args:
        net_file: Network to open.
        manual: Paste positions instead of reading the clipboard.
        at: (lat, lon) to create one warehouse without a window.
    """
    net = load_network(net_file)
    sumo = SumoClient(net_file, binary="sumo" if at else "sumo-gui")
    view, router = MapView(sumo.has_window), Router(net)
    clipboard = None if (manual or at) else open_clipboard()
    try:
        sumo.start()
        sumo.define_vehicle_types()
        for w in parse_warehouses(warehouse_store.read(net_file)):
            view.add_warehouse(w.id, w.lat, w.lon, label=w.id)
        sumo.step()

        if at:
            point = as_lat_lon(at, view.contains)
            if point is None:
                print(f"  {at} is outside this network")
            else:
                create_at(*point, net_file, router, view)
            return

        if clipboard is None and not manual:
            print("Clipboard cannot be read automatically; paste each position instead.")
        print("Existing warehouses are shown as blue squares. Ctrl+C to finish.")
        last_seen = read_clipboard(clipboard) if clipboard else ""
        while True:
            pair, last_seen = wait_for_point(clipboard, last_seen)
            point = as_lat_lon(pair, view.contains)
            if point is None:
                print(f"  {pair} is outside this network, pick again")
                continue
            if create_at(*point, net_file, router, view):
                sumo.step()
                if input("Add another warehouse? (y/N): ").strip().lower() != "y":
                    return
    except (KeyboardInterrupt, EOFError):
        print()
    except SimulationClosed:
        print("SUMO window was closed.")
    finally:
        sumo.close()
        if clipboard is not None:
            clipboard.destroy()


if __name__ == "__main__":
    from main import main
    main(["add-warehouse", *sys.argv[1:]])
