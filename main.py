"""Command line entry point.

    python main.py                         run the app
    python main.py add-warehouse           create warehouses
    python main.py list-warehouses
    python main.py remove-warehouse ID
    python main.py --net other.net.xml     use another network for one run
"""
import argparse
from pathlib import Path

from config.settings import NET_FILE


def main(argv=None):
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--net", default=argparse.SUPPRESS, help="network file")

    parser = argparse.ArgumentParser(description="Delivery management in SUMO.",
                                     parents=[common])
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("run", parents=[common], help="take orders (default)")
    add = commands.add_parser("add-warehouse", parents=[common], help="create warehouses")
    add.add_argument("--manual", action="store_true", help="paste positions yourself")
    add.add_argument("--at", nargs=2, type=float, metavar=("LAT", "LON"),
                     help="create one without a window")
    commands.add_parser("list-warehouses", parents=[common], help="show warehouses")
    remove = commands.add_parser("remove-warehouse", parents=[common], help="delete one")
    remove.add_argument("id")
    args = parser.parse_args(argv)
    net_file = Path(getattr(args, "net", NET_FILE))

    if args.command == "add-warehouse":
        from tools.pick_warehouse import pick
        pick(net_file, manual=args.manual, at=tuple(args.at) if args.at else None)
    elif args.command in ("list-warehouses", "remove-warehouse"):
        from app.cli import warehouse_commands
        if args.command == "list-warehouses":
            warehouse_commands.list_warehouses(net_file)
        else:
            warehouse_commands.remove_warehouse(net_file, args.id)
    else:
        from app.cli.runner import run
        run(net_file)


if __name__ == "__main__":
    main()
