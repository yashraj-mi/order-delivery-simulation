"""Track every vehicle of every warehouse and when it will be free again.

No SUMO or console code. All times are datetime objects that the caller passes in.
"""
from datetime import timedelta


class FleetVehicle:
    """One physical vehicle and the jobs waiting for it.

    Attributes:
        name: Readable name, such as "warehouse_1 two_wheeler #2".
        jobs: Jobs waiting for this vehicle, oldest first.
        current: The job being driven now, or None if it is at the warehouse.
        free_at: Expected time when all its work is finished.
    """

    def __init__(self, name):
        self.name = name
        self.jobs = []
        self.current = None
        self.free_at = None

    def available_from(self, now):
        """Earliest time this vehicle could start a new job."""
        if self.current is None and not self.jobs:
            return now
        # a vehicle that is late is still away, so an idle one must win
        return max(now + timedelta(seconds=1), self.free_at)


class Fleet:
    """All vehicles, grouped by warehouse and vehicle type."""

    def __init__(self, warehouses):
        self.vehicles = {
            w.id: {
                kind: [FleetVehicle(f"{w.id} {kind} #{n}") for n in range(1, total + 1)]
                for kind, total in w.fleet.items()
            }
            for w in warehouses
        }

    def of(self, warehouse, kind):
        """Vehicles of one type at one warehouse (may be empty)."""
        return self.vehicles.get(warehouse, {}).get(kind, [])

    def book(self, job, warehouse, kind, now):
        """Give the job to the vehicle that is free first.

        Sets job.start, job.eta and job.back.

        Returns:
            FleetVehicle: The chosen vehicle, or None if the warehouse owns
                no vehicle of this type.
        """
        choices = self.of(warehouse, kind)
        if not choices:
            return None

        vehicle = min(choices, key=lambda v: v.available_from(now))
        start = vehicle.available_from(now)
        job.start = start
        job.eta = start + timedelta(seconds=job.customer_seconds)
        job.back = start + timedelta(seconds=job.trip_seconds)

        vehicle.free_at = job.back
        vehicle.jobs.append(job)
        return vehicle

    def all(self):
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
        waiting = sum(job.trip_seconds for job in vehicle.jobs)
        vehicle.free_at = now + timedelta(seconds=waiting)

    def busy(self):
        """True while any vehicle is out or has a job waiting."""
        return any(v.current or v.jobs for v in self.all())
