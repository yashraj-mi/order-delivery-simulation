"""Text printed for the user."""
from config.constants import END_TIME, START_TIME


def clock_text(moment):
    return moment.strftime("%I:%M:%S %p")


def print_closed(now):
    print(f"\nCurrent time: {now.strftime('%I:%M %p %Z')}")
    print(f"Orders can be created only from {START_TIME.strftime('%I:%M %p')} "
          f"to {END_TIME.strftime('%I:%M %p')} {now.strftime('%Z')}.")


def print_booking(order, result, now):
    if not result.location_ok:
        print("  No usable road within range of this location.")
        return
    print(f"\nOrder #{order.id}: comparing warehouses")
    for q in result.quotes:
        print(f"  {q.warehouse}: {q.distance:.0f} m, free at {clock_text(q.free_at)}, "
              f"delivery by {clock_text(q.eta)}")
    job = result.job
    if job is None:
        print("No warehouse can deliver here with the required vehicle.")
        return
    print(f"Chosen: {job.hub.name}")
    wait = (job.start - now).total_seconds()
    if wait > 0:
        print(f"  {result.vehicle_name} is free first, at {clock_text(job.start)}")
        print(f"  Waiting time : {wait / 60:.1f} minutes")
    else:
        print(f"  {result.vehicle_name} leaves now")
    print(f"  Delivery by  : {clock_text(job.eta)}")
    print(f"  Vehicle back : {clock_text(job.back)}")


def print_events(events, now):
    for message in events:
        print(f"\n[{clock_text(now)}] {message}")
