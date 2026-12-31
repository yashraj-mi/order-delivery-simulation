"""Roads, routes and driving-time estimates. SUMO must be running."""
import sumolib
import traci

from app.models import RoadPosition
from config.constants import ROAD_SEARCH_RADIUS, TRAFFIC_BUFFER
from config.vehicles import VEHICLES


class Router:
    def __init__(self, net):
        self.net = net

    def nearest_road(self, lat, lon, vehicle_type, radius=ROAD_SEARCH_RADIUS):
        """Closest road the vehicle type may use, or None if none is in range."""
        vclass = VEHICLES[vehicle_type]["vclass"]
        x, y = traci.simulation.convertGeo(lon, lat, fromGeo=True)  # longitude first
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
        return RoadPosition(edge.getID(), pos, lane.getIndex(), distance)

    def route_between(self, start, end, vehicle_type):
        """Edge IDs from one road position to another, or None.

        If the destination is behind the start on the same edge, the route
        goes around a loop, because the vehicle cannot reverse.
        """
        if start.edge != end.edge or end.pos > start.pos:
            edges = traci.simulation.findRoute(start.edge, end.edge, vehicle_type).edges
            return list(edges) or None

        loops = []
        for next_edge in self.net.getEdge(start.edge).getOutgoing():
            if not next_edge.allows(VEHICLES[vehicle_type]["vclass"]):
                continue
            stage = traci.simulation.findRoute(next_edge.getID(), end.edge, vehicle_type)
            if stage.edges:
                loops.append((stage.length, [start.edge] + list(stage.edges)))
        return min(loops)[1] if loops else None

    def route_length(self, edges, start_pos, end_pos):
        """Metres along the route (junction interiors are not counted)."""
        total = sum(self.net.getEdge(e).getLength() for e in edges[:-1])
        return total - start_pos + end_pos

    def drive_seconds(self, edges, start_pos, end_pos, vehicle_type):
        """Estimated driving time.

        Each edge uses the lower of the road limit and the vehicle's top speed.
        TRAFFIC_BUFFER covers junctions and braking. Traffic is ignored.
        """
        top_speed = VEHICLES[vehicle_type]["speed"]
        total = 0.0
        for index, edge_id in enumerate(edges):
            edge = self.net.getEdge(edge_id)
            distance = edge.getLength()
            if index == len(edges) - 1:
                distance = end_pos
            if index == 0:
                distance -= start_pos
            total += distance / min(edge.getSpeed(), top_speed)
        return total * TRAFFIC_BUFFER
