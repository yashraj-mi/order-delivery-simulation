"""Pick warehouse locations on the SUMO map and print config blocks.

    python tools/pick_warehouse.py
    python tools/pick_warehouse.py --net path/to/other.net.xml
    python tools/pick_warehouse.py --manual        # paste instead of auto-detect

In the SUMO window: right-click the spot, then choose
"Copy cursor geo-position to clipboard". The tool reads the clipboard.
Press Ctrl+C to finish.
"""
import argparse
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import traci  # noqa: E402

from app.cli.prompts import ask_int  # noqa: E402
from app.config_loader import load_warehouses  # noqa: E402
from app.simulation.map_view import MapView  # noqa: E402
from app.simulation.routing import Router  # noqa: E402
from app.simulation.sumo_client import SimulationClosed, SumoClient, load_network  # noqa: E402
from config.settings import NET_FILE  # noqa: E402
from config.vehicles import VEHICLES  # noqa: E402

PAIR = re.compile(r"\s*(-?\d+(?:\.\d+)?)\s*[, ]\s*(-?\d+(?:\.\d+)?)\s*")
DEFAULT_FLEET = {"two_wheeler": 2, "car": 1, "van": 1, "truck": 1, "bicycle": 2}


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


def format_block(name, lat, lon, fleet):
    items = ", ".join(f'"{kind}": {count}' for kind, count in fleet.items())
    return ("    {\n"
            f'        "id": "{name}",\n'
            f'        "lat": {lat},\n'
            f'        "lon": {lon},\n'
            f'        "fleet": {{{items}}},\n'
            "    },")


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


def main():
    parser = argparse.ArgumentParser(description="Pick warehouse locations.")
    parser.add_argument("--net", default=str(NET_FILE), help="network file")
    parser.add_argument("--manual", action="store_true", help="paste positions yourself")
    args = parser.parse_args()

    net = load_network(args.net)
    sumo = SumoClient(args.net, binary="sumo-gui")
    view, router = MapView(), Router(net)
    clipboard = None if args.manual else open_clipboard()
    blocks = []
    try:
        sumo.start()
        sumo.define_vehicle_types()
        used = set()
        for w in load_warehouses():
            used.add(w.id)
            view.add_warehouse(w.id, w.lat, w.lon, label=w.id)
        sumo.step()
        if clipboard is None and not args.manual:
            print("Clipboard cannot be read automatically; paste each position instead.")
        print("Existing warehouses are shown as blue squares. Ctrl+C to finish.")

        last_seen = read_clipboard(clipboard) if clipboard else ""
        while True:
            pair, last_seen = wait_for_point(clipboard, last_seen)
            point = as_lat_lon(pair, view.contains)
            if point is None:
                print(f"  {pair} is outside this network, pick again")
                continue
            lat, lon = point
            print(f"\nSelected  lat={lat}  lon={lon}")

            reachable = []
            for kind in VEHICLES:
                road = router.nearest_road(lat, lon, kind)
                if road:
                    reachable.append(kind)
                    print(f"  {kind:<12} road {road.distance_to_road:.0f} m away")
                else:
                    print(f"  {kind:<12} NO road nearby")
            if not reachable:
                print("  No vehicle can reach this spot, pick again")
                continue
            if input("Use this location? (Y/n): ").strip().lower() == "n":
                continue

            default = next_id(used)
            while True:
                name = input(f"Warehouse id [{default}]: ").strip() or default
                if name not in used and re.fullmatch(r"\w+", name):
                    break
                print("  Use a new name with letters, numbers or _ only")
            fleet = {
                kind: ask_int(f"  {kind} count [{DEFAULT_FLEET.get(kind, 0)}]: ",
                              minimum=0, default=DEFAULT_FLEET.get(kind, 0))
                for kind in VEHICLES
            }
            used.add(name)
            view.add_warehouse(name, lat, lon, label=name)
            sumo.step()
            blocks.append(format_block(name, lat, lon, fleet))
            print("\nPaste this inside WAREHOUSES in config/warehouses.py:\n")
            print(blocks[-1])
    except (KeyboardInterrupt, EOFError):
        print()
    except SimulationClosed:
        print("SUMO window was closed.")
    finally:
        sumo.close()
        if clipboard is not None:
            clipboard.destroy()
        if blocks:
            print("\n===== All new warehouses =====\n")
            print("\n".join(blocks))


if __name__ == "__main__":
    main()
