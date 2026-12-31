"""Keyboard thread: reads orders. Never calls TraCI."""
import queue

from app.cli.output import print_closed
from app.cli.prompts import ask_int, ask_location, ask_text
from app.models import Order
from app.services import ordering_hours


def _check_open():
    now = ordering_hours.now_local()
    if ordering_hours.is_open(now):
        return True
    print_closed(now)
    return False


def create_order(order_id):
    """Return a new Order, or None if ordering is closed."""
    if not _check_open():
        return None
    print(f"Current IST Time: {ordering_hours.now_local().strftime('%I:%M:%S %p')}")
    print(f"\n--- Create order #{order_id} ---")
    order = Order(id=order_id,
                  customer=ask_text("Customer name : "),
                  address=ask_text("Address       : "),
                  item=ask_text("Item          : "),
                  quantity=ask_int("Quantity      : "))
    # check again: the closing time may have passed while typing
    return order if _check_open() else None


def take_orders(requests):
    """Put (order, lat, lon, reply) on `requests` and wait for the answer.

    The answer is True if the order was handled, False to ask the location
    again. None is always put on the queue at the end.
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
                if reply.get():
                    break
            order_id += 1
            if input("\nCreate another order? (y/n): ").strip().lower() != "y":
                break
    except EOFError:
        pass
    finally:
        requests.put(None)
