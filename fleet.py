"""Track every vehicle of every warehouse and when it will be free again.

This module has no SUMO or console code. All times are datetime objects
that the caller passes in.
"""
from datetime import timedelta

# number of vehicles owned by each warehouse
FLEET = {
    "warehouse_1": {"two_wheeler": 2, "car": 2, "van": 2, "truck": 1, "bicycle": 3},
    "warehouse_2": {"two_wheeler": 2, "car": 1, "van": 1, "truck": 1, "bicycle": 2},
}


class Vehicle:
    """One physical vehicle and the jobs waiting for it.

    Attributes:
        name: Readable name, such as "warehouse_1 two_wheeler #2".
        jobs: Orders waiting for this vehicle, oldest first.
        current: The job being driven now, or None if it is at the warehouse.
        free_at: Expected time when all its work is finished.
    """

    def __init__(self, name):
        self.name = name
        self.jobs = []
        self.current = None
        self.free_at = None

    def available_from(self, now):
        """Earliest time this vehicle could start a new order."""
        if self.current is None and not self.jobs:
            return now
        # a vehicle that is late is still away, so an idle one must win
        return max(now + timedelta(seconds=1), self.free_at)


class Fleet:
    """All vehicles, grouped by warehouse and vehicle type."""

    def __init__(self, counts=FLEET):
        self.vehicles = {
            warehouse: {
                kind: [Vehicle(f"{warehouse} {kind} #{n}") for n in range(1, total + 1)]
                for kind, total in kinds.items()
            }
            for warehouse, kinds in counts.items()
        }

    def book(self, job, warehouse, kind, now):
        """Give the job to the vehicle that is free first.

        Args:
            job: Dict with "trip_seconds" (out, handover and back) and
                "customer_seconds" (out and handover). It gains "start",
                "eta" and "back".
            warehouse: Warehouse name.
            kind: Vehicle type.
            now: Current time.

        Returns:
            Vehicle: The chosen vehicle, or None if the warehouse owns
                no vehicle of this type.
        """
        choices = self.vehicles.get(warehouse, {}).get(kind)
        if not choices:
            return None

        # minimum of all the free times
        vehicle = min(choices, key=lambda v: v.available_from(now))
        start = vehicle.available_from(now)

        job["start"] = start
        job["eta"] = start + timedelta(seconds=job["customer_seconds"])
        job["back"] = start + timedelta(seconds=job["trip_seconds"])

        vehicle.free_at = job["back"]   # latest time includes this delivery
        vehicle.jobs.append(job)
        return vehicle

    def all(self):
        """Every vehicle of every warehouse."""
        return [v for kinds in self.vehicles.values()
                for group in kinds.values() for v in group]

    def start_next(self, vehicle):
        """If the vehicle is at the warehouse, return its next job, else None."""
        if vehicle.current is None and vehicle.jobs:
            vehicle.current = vehicle.jobs.pop(0)
            return vehicle.current
        return None

    def returned(self, vehicle, now):
        """Mark the vehicle as back and correct its free time using the real time."""
        vehicle.current = None
        waiting = sum(job["trip_seconds"] for job in vehicle.jobs)
        vehicle.free_at = now + timedelta(seconds=waiting)

    def busy(self):
        """True while any vehicle is out or has a job waiting."""
        return any(v.current or v.jobs for v in self.all())