"""list-warehouses and remove-warehouse."""
from app import warehouse_store


def list_warehouses(net_file):
    entries = warehouse_store.read(net_file)
    if not entries:
        print("No warehouses for this network. Run: python main.py add-warehouse")
    for e in entries:
        fleet = ", ".join(f"{kind} {count}" for kind, count in e["fleet"].items() if count)
        print(f"{e['id']}: lat {e['lat']}, lon {e['lon']} | {fleet}")


def remove_warehouse(net_file, name):
    entries = warehouse_store.read(net_file)
    kept = [e for e in entries if e["id"] != name]
    if len(kept) == len(entries):
        raise SystemExit(f"No warehouse named {name}")
    warehouse_store.save(net_file, kept)
    print(f"Removed {name}")
