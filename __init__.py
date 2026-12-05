"""Geospatial Decision-Support System for Railway Maintenance Infrastructure.

Exact p-Median Location–Allocation of Train Maintenance Workshops.
"""
__version__ = "1.0.0"

from .analysis import analyser
from .cleaning import nettoyer_ateliers, nettoyer_etablissements
from .data_io import identifier_fichiers, trouver_dossier
from .optimization import evaluer, p_mediane

__all__ = ["analyser", "nettoyer_etablissements", "nettoyer_ateliers", "identifier_fichiers",
           "trouver_dossier", "p_mediane", "evaluer", "__version__"]
