"""All SUMO / TraCI work: map, markers, hub selection and delivery.

A round trip works like this:
    nearest_road      turns a latitude/longitude into a position on a road
    find_nearest_hub  picks the warehouse with the shortest drive
    deliver           drives warehouse -> customer -> warehouse

Terms used in the docstrings:
    edge           one direction of a road in the SUMO network
    road position  dict with "edge" (ID), "pos" (metres along the lane),
                   "lane" (index) and "distance_to_road" (metres)
    hub            dict with "name", "road" (road position), "distance"
                   (metres), "go" and "back" (lists of edge IDs)
    vehicle        a key of VEHICLES, such as "two_wheeler" or "truck"

Requirements:
    SUMO with TraCI and sumolib, and a network built from OpenStreetMap
    so that latitude and longitude can be converted. Set the
    SUMO_BINARY environment variable to "sumo" to run without a window.
"""
import math
import os
import sys
import warnings

import sumolib
# import libsumo as traci
import traci
warnings.filterwarnings("ignore", message=".*rtree.*")  # harmless sumolib notice

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
NET_FILE = os.path.join(BASE_DIR, "network", "chandkheda.net.xml")
GUI_FILE = os.path.join(BASE_DIR, "gui_settings.xml")
VIEW = "View #0"
RED = (255, 0, 0, 255)
BLUE = (0, 90, 255, 255)

# vehicle types an order can ask for; add a new one here
# vclass decides which roads are allowed, speed is in m/s, sizes are in metres
VEHICLES = {
    "two_wheeler": {"vclass": "motorcycle", "shape": "motorcycle",
                    "length": 2.2, "width": 0.9, "speed": 13.9, "color": (255, 140, 0, 255)},
    "car":         {"vclass": "passenger", "shape": "passenger",
                    "length": 4.3, "width": 1.8, "speed": 13.9, "color": (255, 255, 0, 255)},
    "van":         {"vclass": "delivery", "shape": "delivery",
                    "length": 5.5, "width": 2.0, "speed": 11.1, "color": (0, 255, 255, 255)},
    "truck":       {"vclass": "truck", "shape": "truck",
                    "length": 7.1, "width": 2.4, "speed": 8.3, "color": (255, 0, 255, 255)},
    "bicycle":     {"vclass": "bicycle", "shape": "bicycle",
                    "length": 1.6, "width": 0.65, "speed": 4.2, "color": (255, 255, 255, 255)},
}
DELIVERY_SECONDS = 45      # time spent handing over the parcel
MAX_TRIP_SECONDS = 7200    # safety limit for one round trip

# delivery partner warehouses: (id, latitude, longitude)
WAREHOUSES = [
    ("warehouse_1", 23.10644254037954, 72.6008051633835),
    ("warehouse_2", 23.106176100316965, 72.58835434913637),
]


class SumoHandler:
    """Owns the SUMO connection and everything drawn or driven in it.

    Attributes:
        net: Network loaded with sumolib, used to search roads.
        net_file: Path of the network file.
        started: True while the TraCI connection is open.
        points: Map positions (x, y) of all markers, used to fit the view.
    """
    def __init__(self, net_file=NET_FILE):
        """Load the network. SUMO itself is not started here.

        Args:
            net_file: Path to a .net.xml (or .net.xml.gz) file.

        Raises:
            SystemExit: If the file is missing or has no geo-coordinates.
        """
        if not os.path.isfile(net_file):
            sys.exit(f"Network file not found: {net_file}")
        self.net = sumolib.net.readNet(net_file)
        if not self.net.hasGeoProj():
            sys.exit("This network has no geo-coordinates. Build it from OpenStreetMap.")
        self.net_file = net_file
        self.started = False
        self.points = []  # marker positions, used to fit the view

    # ---------- setup ----------
    def start(self):
        """Start SUMO, define the vehicle types and mark the warehouses.

        Calling it again while SUMO is running does nothing.
        """
        if self.started:
            return
        binary = sumolib.checkBinary(os.environ.get("SUMO_BINARY", "sumo-gui"))
        command = [binary, "-n", self.net_file, "--start", "--no-step-log"]
        if "gui" in os.path.basename(binary):
            command += ["--gui-settings-file", GUI_FILE, "--quit-on-end", "--delay", "1000"]
        traci.start(command)
        self.started = True

        self.define_vehicle_types()
        self.show_warehouses()

    def define_vehicle_types(self):
        """Create one SUMO vehicle type for every entry in VEHICLES."""
        for name, spec in VEHICLES.items():
            traci.vehicletype.copy("DEFAULT_VEHTYPE", name)
            traci.vehicletype.setVehicleClass(name, spec["vclass"])
            traci.vehicletype.setShapeClass(name, spec["shape"])
            traci.vehicletype.setLength(name, spec["length"])
            traci.vehicletype.setWidth(name, spec["width"])
            traci.vehicletype.setMaxSpeed(name, spec["speed"])

    def show_warehouses(self):
        """Draw a blue square for each warehouse in WAREHOUSES.

        Prints a warning for any warehouse outside the network.
        """
        for name, lat, lon in WAREHOUSES:
            if self._add_marker(name, "Delivery partner warehouse", lat, lon, BLUE, square=True):
                print(f"Marked {name}")
            else:
                print(f"WARNING: {name} is outside the network, not marked")
        self.fit_view()
        traci.simulationStep()

    # ---------- markers ----------
    def show_location(self, name, label, lat, lon, vehicle):
        """Find the customer's road and mark the customer in red.

        Starts SUMO if needed.

        Args:
            name: Unique marker ID, such as "order_1".
            label: Text shown beside the marker.
            lat: Latitude of the customer.
            lon: Longitude of the customer.
            vehicle: Vehicle type that will make the delivery.

        Returns:
            dict: The customer's road position.
            None: If no road usable by the vehicle is within 200 m.
        """
        self.start()
        road = self.nearest_road(lat, lon, vehicle)
        if road is None:
            print(f"  No road for a {vehicle} within 200 m.")
            return None
        self._add_marker(name, label, lat, lon, RED)
        self.fit_view()
        traci.simulationStep()
        return road

    def _add_marker(self, name, label, lat, lon, color, square=False):
        """Draw a point with an outline at a geographic location.

        Args:
            name: Unique marker ID.
            label: Text shown beside the marker.
            lat: Latitude.
            lon: Longitude.
            color: Tuple (red, green, blue, opacity), each 0 to 255.
            square: True for a square outline, False for a circle.

        Returns:
            tuple: The map position (x, y) in metres.
            None: If the location is outside the network; nothing is drawn.
        """
        x, y = traci.simulation.convertGeo(lon, lat, fromGeo=True)  # longitude first
        (xmin, ymin), (xmax, ymax) = traci.simulation.getNetBoundary()
        if not (xmin <= x <= xmax and ymin <= y <= ymax):
            return None

        traci.poi.add(name, x, y, color, poiType=label, layer=202, width=8, height=8)
        if square:
            shape = [(x - 25, y - 25), (x + 25, y - 25), (x + 25, y + 25),
                     (x - 25, y + 25), (x - 25, y - 25)]
        else:
            shape = [(x + 20 * math.cos(math.radians(a)), y + 20 * math.sin(math.radians(a)))
                     for a in range(0, 361, 15)]
        traci.polygon.add(f"outline_{name}", shape, color, fill=False, layer=201, lineWidth=3)
        self.points.append((x, y))
        return x, y

    def fit_view(self, margin=150):
        """Zoom the window so that every marker is visible.

        Does nothing without a window or before any marker exists.

        Args:
            margin: Extra space around the markers, in metres.
        """
        if not self.points or not traci.hasGUI():
            return
        xs, ys = zip(*self.points)
        traci.gui.setBoundary(VIEW, min(xs) - margin, min(ys) - margin,
                              max(xs) + margin, max(ys) + margin)

    # ---------- roads and routes ----------
    def nearest_road(self, lat, lon, vehicle, radius=200):
        """Find the closest road that the vehicle type is allowed to use.

        Args:
            lat: Latitude.
            lon: Longitude.
            vehicle: Vehicle type name.
            radius: Search distance in metres.

        Returns:
            dict: Road position. "pos" is kept away from the ends of the lane.
            None: If no allowed road is within the radius.
        """
        vclass = VEHICLES[vehicle]["vclass"]
        x, y = traci.simulation.convertGeo(lon, lat, fromGeo=True)  # no pyproj needed
        candidates = [(dist, edge) for edge, dist in self.net.getNeighboringEdges(x, y, radius)
                      if edge.allows(vclass)]
        if not candidates:
            return None
        distance, edge = min(candidates, key=lambda item: item[0])
        lane = next(l for l in edge.getLanes() if l.allows(vclass))
        offset = sumolib.geomhelper.polygonOffsetWithMinimumDistanceToPoint((x, y), lane.getShape())
        length = lane.getLength()
        # keep the position safely inside the lane
        pos = max(min(offset, length - 1.0), min(1.0, length / 2))
        return {"edge": edge.getID(), "pos": pos, "lane": lane.getIndex(),
                "distance_to_road": distance}

    def route_between(self, start, end, vehicle):
        """Find the edges to drive from one road position to another.

        If the destination is behind the start on the same edge, the route
        goes around a loop, because the vehicle cannot reverse.

        Args:
            start: Road position to leave from.
            end: Road position to reach.
            vehicle: Vehicle type name.

        Returns:
            list: Edge IDs, beginning with the start edge and ending with the
                destination edge.
            None: If there is no route.
        """
        if start["edge"] != end["edge"] or end["pos"] > start["pos"]:
            edges = traci.simulation.findRoute(start["edge"], end["edge"], vehicle).edges
            return list(edges) or None

        # destination is behind us on the same road: drive around the block
        loops = []
        for next_edge in self.net.getEdge(start["edge"]).getOutgoing():
            if not next_edge.allows(VEHICLES[vehicle]["vclass"]):
                continue
            stage = traci.simulation.findRoute(next_edge.getID(), end["edge"], vehicle)
            if stage.edges:
                loops.append((stage.length, [start["edge"]] + list(stage.edges)))
        return min(loops)[1] if loops else None

    def route_length(self, edges, start_pos, end_pos):
        """Calculate the driving distance along a route.

        The short sections inside junctions are not counted, so the result
        is slightly below the real distance.

        Args:
            edges: Edge IDs of the route.
            start_pos: Starting position on the first edge, in metres.
            end_pos: Final position on the last edge, in metres.

        Returns:
            float: Distance in metres.
        """
        total = sum(self.net.getEdge(e).getLength() for e in edges[:-1])
        return total - start_pos + end_pos
    
    def estimate_delivery_time(self, hub, customer, vehicle):
        """
        Estimate the seconds from leaving the warehouse to completing the handover.

        Uses the slower of the road's speed limit and the vehicle's top speed.
        A 20% buffer covers junctions, speeding up and braking.
        """
        top_speed = VEHICLES[vehicle]["speed"]
        edges = hub["go"]
        driving = 0.0

        for index, edge_id in enumerate(edges):
            edge = self.net.getEdge(edge_id)
            distance = edge.getLength()
            if index == len(edges) - 1:          # stop at the customer
                distance = customer["pos"]
            if index == 0:                       # start at the warehouse
                distance -= hub["road"]["pos"]
            driving += distance / min(edge.getSpeed(), top_speed)

        return driving * 1.2 + DELIVERY_SECONDS

    def find_nearest_hub(self, customer, vehicle):
        """Pick the warehouse with the shortest drive to the customer.

        Only warehouses with both an outward and a return route are
        considered. The distance of each one is printed.

        Args:
            customer: Customer's road position.
            vehicle: Vehicle type name.

        Returns:
            dict: The chosen hub.
            None: If no warehouse can make the round trip.
        """
        best = None
        for name, lat, lon in WAREHOUSES:
            hub = self.nearest_road(lat, lon, vehicle)
            if hub is None:
                continue
            go = self.route_between(hub, customer, vehicle)
            back = self.route_between(customer, hub, vehicle)
            if not go or not back:
                print(f"  {name}: no round trip possible")
                continue
            distance = self.route_length(go, hub["pos"], customer["pos"])
            print(f"  {name}: {distance:.0f} m by road")
            if best is None or distance < best["distance"]:
                best = {"name": name, "road": hub, "distance": distance,
                        "go": go, "back": back}
        return best

    # ---------- delivery ----------
    def dispatch(self, order_id, hub, customer, vehicle, parking=False):
        """Add a vehicle for one round trip without advancing the simulation.

        The vehicle starts moving at later simulation steps, so several can
        be dispatched first and then run together.

        Args:
            order_id: Order number; must not have been dispatched before.
            hub: Hub returned by find_nearest_hub.
            customer: Customer's road position.
            vehicle: Vehicle type name.
            parking: True to stop beside the lane at the customer, so that
                other vehicles can pass.

        Returns:
            str: ID of the new vehicle, such as "van_3".
        """
        car, route_id = f"{vehicle}_{order_id}", f"route_{order_id}"
        go, back = hub["go"], hub["back"]

        # one route for the whole trip; the customer's edge appears only once at the join
        traci.route.add(route_id, go + back[1:])
        traci.vehicle.add(car, route_id, typeID=vehicle, departLane="best",
                          departPos=str(hub["road"]["pos"]),
                          arrivalPos=str(hub["road"]["pos"]))
        traci.vehicle.setColor(car, VEHICLES[vehicle]["color"])
        traci.vehicle.setStop(car, customer["edge"], pos=customer["pos"],
                              laneIndex=customer["lane"], duration=DELIVERY_SECONDS,
                              flags=1 if parking else 0)  # 1 = park off the lane
        return car
        

    def deliver(self, order_id, hub, customer, vehicle):
        """Run one delivery from start to finish.

        Dispatches the vehicle and steps the simulation until it is back at
        the warehouse.

        Args:
            order_id: Order number.
            hub: Hub returned by find_nearest_hub.
            customer: Customer's road position.
            vehicle: Vehicle type name.

        Returns:
            bool: True if the parcel was delivered and the vehicle returned.
                False if it finished without delivering, or did not finish
                within MAX_TRIP_SECONDS of simulated time (it is then removed).
        """
        car = self.dispatch(order_id, hub, customer, vehicle)

        print(f"  {car} is leaving {hub['name']}")
        deadline = traci.simulation.getTime() + MAX_TRIP_SECONDS
        started = traci.simulation.getTime()
        at_customer = delivered = False

        while traci.simulation.getTime() < deadline:
            traci.simulationStep()
            if car in traci.simulation.getArrivedIDList():
                minutes = (traci.simulation.getTime() - started) / 60
                if delivered:
                    print(f"  {car} is back at {hub['name']} ({minutes:.1f} simulated minutes)")
                return delivered
            if car not in traci.vehicle.getIDList():
                continue  # still waiting to enter the road

            stopped = traci.vehicle.isStopped(car)
            if stopped and not at_customer:
                at_customer = True
                print("  Reached the customer, handing over the parcel")
            elif at_customer and not stopped and not delivered:
                delivered = True
                print("  Parcel delivered, returning to the warehouse")

        print("  Delivery did not finish in time")
        traci.vehicle.remove(car)
        return False

    def close(self):
        """Close the TraCI connection. Safe to call more than once."""
        if not self.started:
            return
        try:
            traci.close()
        except traci.exceptions.FatalTraCIError:
            pass
        self.started = False