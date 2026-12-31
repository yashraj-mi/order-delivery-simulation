"""Follow vehicles on the road and send out waiting jobs."""
from app.models import OrderStatus


class DeliveryService:
    def __init__(self, fleet, sumo):
        self.fleet = fleet
        self.sumo = sumo

    def update(self, now):
        """Call after every simulation step.

        For every vehicle in the fleet:
            1. If it has arrived home, mark the order delivered (or failed if
               there was no handover) and free the vehicle.
            2. While on the road, note when it stops at the customer and when
               it moves again (parcel handed over).
            3. If it is free and has a waiting job, dispatch it.

        Returns:
            list: Messages describing what happened.
        """
        events = []
        arrived = self.sumo.arrived_ids()
        running = self.sumo.running_ids()

        for vehicle in self.fleet.all():
            job = vehicle.current
            if job:
                order = job.order
                if job.car in arrived:
                    order.status = (OrderStatus.DELIVERED if job.handed_over
                                    else OrderStatus.FAILED)
                    self.fleet.returned(vehicle, now)
                    events.append(f"{vehicle.name} is back, order #{order.id}: "
                                  f"{order.status.value}")
                elif job.car in running:
                    if self.sumo.is_stopped(job.car):
                        job.at_customer = True
                    elif job.at_customer and not job.handed_over:
                        job.handed_over = True
                        events.append(f"Order #{order.id} handed to {order.customer}")

            job = self.fleet.start_next(vehicle)
            if job:
                job.car = self.sumo.dispatch(job.order.id, job.hub, job.customer,
                                             job.vehicle_type)
                job.order.status = OrderStatus.OUT_FOR_DELIVERY
                events.append(f"{vehicle.name} left with order #{job.order.id}")
        return events
