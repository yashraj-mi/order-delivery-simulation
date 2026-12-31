"""Choose the warehouse that can deliver earliest and reserve a vehicle."""
from datetime import timedelta

from app.models import BookingResult, Hub, Job, OrderStatus, Quote
from app.services.vehicle_selector import select_vehicle
from config.constants import DELIVERY_SECONDS


class BookingService:
    def __init__(self, warehouses, fleet, router, map_view):
        self.warehouses = warehouses
        self.fleet = fleet
        self.router = router
        self.map_view = map_view

    def book(self, order, lat, lon, now):
        """Book a delivery. Nothing is dispatched here.

        For every warehouse that owns the vehicle type and has a route there
        and back:
            delivery time = when its first vehicle is free
                            + driving time to the customer + handover time
        The earliest delivery wins; if equal, the shorter drive wins.

        Returns:
            BookingResult
        """
        kind = select_vehicle(order.quantity)
        customer = self.router.nearest_road(lat, lon, kind)
        if customer is None:
            return BookingResult(location_ok=False)

        self.map_view.add_customer(f"order_{order.id}",
                                   f"{order.customer}, {order.address}", lat, lon)

        result = BookingResult(location_ok=True)
        best = None   # ((eta, distance), job)
        for warehouse in self.warehouses:
            offer = self._offer(warehouse, order, customer, kind, now)
            if offer is None:
                continue
            quote, job = offer
            result.quotes.append(quote)
            key = (quote.eta, quote.distance)
            if best is None or key < best[0]:
                best = (key, job)

        if best is None:
            order.status = OrderStatus.CANNOT_DELIVER
            return result

        job = best[1]
        vehicle = self.fleet.book(job, job.hub.name, kind, now)
        order.warehouse = job.hub.name
        order.status = OrderStatus.BOOKED
        result.job = job
        result.vehicle_name = vehicle.name
        return result

    def _offer(self, warehouse, order, customer, kind, now):
        """Return (Quote, Job) for one warehouse, or None if it cannot deliver."""
        owned = self.fleet.of(warehouse.id, kind)
        if not owned:
            return None
        road = self.router.nearest_road(warehouse.lat, warehouse.lon, kind)
        if road is None:
            return None
        go = self.router.route_between(road, customer, kind)
        back = self.router.route_between(customer, road, kind)
        if not go or not back:
            return None

        distance = self.router.route_length(go, road.pos, customer.pos)
        out = self.router.drive_seconds(go, road.pos, customer.pos, kind)
        home = self.router.drive_seconds(back, customer.pos, road.pos, kind)

        free_at = min(v.available_from(now) for v in owned)
        eta = free_at + timedelta(seconds=out + DELIVERY_SECONDS)
        job = Job(order=order,
                  hub=Hub(warehouse.id, road, distance, go, back),
                  customer=customer,
                  vehicle_type=kind,
                  customer_seconds=out + DELIVERY_SECONDS,
                  trip_seconds=out + DELIVERY_SECONDS + home)
        return Quote(warehouse.id, distance, free_at, eta), job
