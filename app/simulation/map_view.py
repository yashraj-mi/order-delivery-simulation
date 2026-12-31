"""Markers and zoom in the SUMO window."""
import math

import traci

from config.constants import (CUSTOMER_COLOR, VIEW_ID, VIEW_MARGIN,
                              WAREHOUSE_COLOR)


class MapView:
    def __init__(self, has_window=True):
        self.has_window = has_window
        self.points = []   # marker positions (x, y), used to fit the view

    def add_warehouse(self, name, lat, lon, label="Delivery partner warehouse"):
        return self._add_marker(name, label, lat, lon, WAREHOUSE_COLOR, square=True)

    def add_customer(self, name, label, lat, lon):
        return self._add_marker(name, label, lat, lon, CUSTOMER_COLOR)

    def contains(self, lat, lon):
        """True if the location is inside the network."""
        x, y = traci.simulation.convertGeo(lon, lat, fromGeo=True)
        (xmin, ymin), (xmax, ymax) = traci.simulation.getNetBoundary()
        return xmin <= x <= xmax and ymin <= y <= ymax

    def fit(self, margin=VIEW_MARGIN):
        """Zoom so every marker is visible. Does nothing without a window."""
        if not self.points or not self.has_window:
            return
        xs, ys = zip(*self.points)
        traci.gui.setBoundary(VIEW_ID, min(xs) - margin, min(ys) - margin,
                              max(xs) + margin, max(ys) + margin)

    def _add_marker(self, name, label, lat, lon, color, square=False):
        """Draw a point with an outline. Returns False if outside the network."""
        if not self.contains(lat, lon):
            return False
        x, y = traci.simulation.convertGeo(lon, lat, fromGeo=True)
        traci.poi.add(name, x, y, color, poiType=label, layer=202, width=8, height=8)
        if square:
            shape = [(x - 25, y - 25), (x + 25, y - 25), (x + 25, y + 25),
                     (x - 25, y + 25), (x - 25, y - 25)]
        else:
            shape = [(x + 20 * math.cos(math.radians(a)), y + 20 * math.sin(math.radians(a)))
                     for a in range(0, 361, 15)]
        traci.polygon.add(f"outline_{name}", shape, color, fill=False, layer=201, lineWidth=3)
        self.points.append((x, y))
        self.fit()
        return True
