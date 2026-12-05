"""Calculs de distances géodésiques (formule de haversine)."""
from __future__ import annotations

import numpy as np


def haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0088
    p1, p2 = np.radians(lat1), np.radians(lat2)
    a = np.sin((p2 - p1) / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin((np.radians(lon2) - np.radians(lon1)) / 2) ** 2
    return 2 * r * np.arcsin(np.sqrt(a))


def matrice_distances(a, b):
    return haversine_km(a["lat"].values[:, None], a["lon"].values[:, None],
                        b["lat"].values[None, :], b["lon"].values[None, :])
