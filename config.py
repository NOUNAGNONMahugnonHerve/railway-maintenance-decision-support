"""Paramètres du projet (tous modifiables) : hypothèses de décision, pondérations, constantes."""
from __future__ import annotations

import re


ANNEE_REFERENCE = 2025          # année de référence pour l'âge des gares (export des données : 02/01/2025)


RAYON_DEFAUT_KM = 40            # rayon d'intervention d'un atelier (hypothèse, réglable dans le tableau de bord)


SEUIL_COUVERTURE = 0.95         # part (pondérée) des gares à couvrir pour fixer le nombre d'ateliers recommandé


K_MAX = 8                       # nombre maximal d'ateliers étudié


SEUIL_ZONE_KM = 30              # deux gares non couvertes à moins de 30 km forment une même « zone »


BBOX_TOGO = (-0.2, 1.9, 5.8, 11.3)   # lon_min, lon_max, lat_min, lat_max (contrôle de cohérence des coordonnées)


DOUBLON_KM = 0.10               # deux enregistrements de même nom à moins de 100 m = doublon


STATUTS = ["En service", "Fermé", "Autre / indéterminé", "Abandonné", "Non renseigné"]


# Poids de la demande de maintenance par statut (scénario B)
POIDS_STATUT = {"En service": 3.0, "Fermé": 1.5, "Autre / indéterminé": 1.5,
                "Abandonné": 1.0, "Non renseigné": 1.0}


# Indice de priorité d'intervention (0-100) : poids des trois composantes
POIDS_PRIORITE = {"distance": 0.5, "statut": 0.3, "anciennete": 0.2}


SCORE_STATUT = {"En service": 1.0, "Fermé": 0.5, "Autre / indéterminé": 0.5,
                "Abandonné": 0.25, "Non renseigné": 0.25}


SCENARIOS = {
    "A": "Réseau en service (gares exploitées uniquement)",
    "B": "Réseau complet pondéré (réhabilitation)",
}


MANQUANTS = {"", "n/a", "n.a.", "n.a", "na", "nsp", "nan", "none", "null", "-", "--"}


JOURS = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"]


JOURS_ABR = ["Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim"]


RE_POINT = re.compile(r"POINT\s*\(\s*(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)\s*\)", re.I)


RE_PREFIXE = re.compile(
    r"^(gare|halte)\s+ferroviaire\s+(?:de\s+la\s+|de\s+l['’]|de\s+|du\s+|des\s+|d['’]\s*)?", re.I)
