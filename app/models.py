"""Data objects passed between the layers. No SUMO or console code."""
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class OrderStatus(str, Enum):
    CREATED = "created"
    BOOKED = "booked"
    OUT_FOR_DELIVERY = "out_for_delivery"
    DELIVERED = "delivered"
    FAILED = "failed"
    CANNOT_DELIVER = "cannot_deliver"


@dataclass
class Order:
    id: int
    customer: str
    address: str
    item: str
    quantity: int
    status: OrderStatus = OrderStatus.CREATED
    warehouse: str | None = None


@dataclass(frozen=True)
class Warehouse:
    id: str
    lat: float
    lon: float
    fleet: dict            # vehicle type -> number owned


@dataclass(frozen=True)
class RoadPosition:
    edge: str              # one direction of a road
    pos: float             # metres along the lane
    lane: int
    distance_to_road: float = 0.0


@dataclass(frozen=True)
class Hub:
    """A warehouse together with its routes to one customer."""
    name: str
    road: RoadPosition
    distance: float        # metres from the warehouse to the customer
    go: list               # edge IDs to the customer
    back: list             # edge IDs back to the warehouse


@dataclass
class Job:
    """One round trip for one order."""
    order: Order
    hub: Hub
    customer: RoadPosition
    vehicle_type: str
    customer_seconds: float            # out + handover
    trip_seconds: float                # out + handover + back
    start: datetime | None = None      # set by Fleet.book
    eta: datetime | None = None
    back: datetime | None = None
    car: str | None = None             # SUMO vehicle ID, set when dispatched
    at_customer: bool = False
    handed_over: bool = False


@dataclass
class Quote:
    """What one warehouse offers for an order."""
    warehouse: str
    distance: float
    free_at: datetime
    eta: datetime


@dataclass
class BookingResult:
    location_ok: bool                  # False: ask for the location again
    quotes: list = field(default_factory=list)
    job: Job | None = None             # None: no warehouse can deliver
    vehicle_name: str | None = None
