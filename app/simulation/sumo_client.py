"""SUMO process, TraCI connection and vehicles."""
import os
import warnings

import sumolib
import traci

from config.constants import DELIVERY_SECONDS
from config.settings import GUI_SETTINGS_FILE, SUMO_BINARY
from config.vehicles import VEHICLES

warnings.filterwarnings("ignore", message=".*rtree.*")  # harmless sumolib notice

SimulationClosed = traci.exceptions.FatalTraCIError


def load_network(net_file):
    """Load a network with sumolib and check it has geo-coordinates.

    Raises:
        SystemExit: If the file is missing or has no geo-coordinates.
    """
    if not os.path.isfile(net_file):
        raise SystemExit(f"Network file not found: {net_file}\n"
                         "See network/README.md")
    net = sumolib.net.readNet(str(net_file))
    if not net.hasGeoProj():
        raise SystemExit("This network has no geo-coordinates. Build it from OpenStreetMap.")
    return net


class SumoClient:
    def __init__(self, net_file, binary=SUMO_BINARY):
        self.net_file = str(net_file)
        self.binary = binary
        self.started = False

    @property
    def has_window(self):
        return "gui" in os.path.basename(self.binary)

    def start(self):
        if self.started:
            return
        binary = sumolib.checkBinary(self.binary)
        command = [binary, "-n", self.net_file, "--start", "--no-step-log"]
        if self.has_window:
            # pacing is done by the app (SIM_SPEED), so the window adds no delay
            command += ["--gui-settings-file", str(GUI_SETTINGS_FILE),
                        "--quit-on-end", "--delay", "0"]
        traci.start(command)
        self.started = True

    def close(self):
        """Safe to call more than once."""
        if not self.started:
            return
        try:
            traci.close()
        except SimulationClosed:
            pass
        self.started = False

    def define_vehicle_types(self):
        for name, spec in VEHICLES.items():
            traci.vehicletype.copy("DEFAULT_VEHTYPE", name)
            traci.vehicletype.setVehicleClass(name, spec["vclass"])
            traci.vehicletype.setShapeClass(name, spec["shape"])
            traci.vehicletype.setLength(name, spec["length"])
            traci.vehicletype.setWidth(name, spec["width"])
            traci.vehicletype.setMaxSpeed(name, spec["speed"])

    def step(self):
        traci.simulationStep()

    def time(self):
        """Simulated seconds."""
        return traci.simulation.getTime()

    def arrived_ids(self):
        return traci.simulation.getArrivedIDList()

    def running_ids(self):
        return traci.vehicle.getIDList()

    def is_stopped(self, car):
        return traci.vehicle.isStopped(car)

    def dispatch(self, order_id, hub, customer, vehicle_type):
        """Add a vehicle for one round trip: warehouse, customer, warehouse.

        The vehicle parks off the lane at the customer, so others can pass.

        Returns:
            str: ID of the new vehicle, such as "van_3".
        """
        car, route_id = f"{vehicle_type}_{order_id}", f"route_{order_id}"
        # the customer's edge appears only once at the join
        traci.route.add(route_id, hub.go + hub.back[1:])
        traci.vehicle.add(car, route_id, typeID=vehicle_type, departLane="best",
                          departPos=str(hub.road.pos), arrivalPos=str(hub.road.pos))
        traci.vehicle.setColor(car, VEHICLES[vehicle_type]["color"])
        traci.vehicle.setStop(car, customer.edge, pos=customer.pos,
                              laneIndex=customer.lane, duration=DELIVERY_SECONDS,
                              flags=1)  # 1 = park off the lane
        return car
