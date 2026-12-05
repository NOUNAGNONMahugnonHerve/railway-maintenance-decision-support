"""Exports CSV : gares nettoyées, plans d'implantation, priorités."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd


def exporter_csv(gares, ateliers, res, dossier):
    dossier = Path(dossier)
    gares.to_csv(dossier / "etablissements_nettoyes.csv", index=False, sep=";", encoding="utf-8-sig")
    if len(ateliers):
        ateliers.to_csv(dossier / "ateliers_nettoyes.csv", index=False, sep=";", encoding="utf-8-sig")
    lignes = []
    for sc in ("A", "B"):
        s = res["scenarios"][sc]
        k = s["k_reco"]
        sol = s["solutions"][k]
        for rang, j in enumerate(sol["sites"], 1):
            aff = np.where(sol["aff"] == j)[0]
            lignes.append({"scenario": sc, "nb_ateliers": k, "rang_priorite": rang, "gare_site": gares.iloc[j]["nom"],
                           "prefecture": gares.iloc[j]["prefecture"], "region": gares.iloc[j]["region"],
                           "lon": gares.iloc[j]["lon"], "lat": gares.iloc[j]["lat"], "gares_desservies": len(aff),
                           "distance_moyenne_km": round(float(sol["d"][aff].mean()), 1) if len(aff) else None})
    pd.DataFrame(lignes).to_csv(dossier / "plans_implantation.csv", index=False, sep=";", encoding="utf-8-sig")
    B = res["scenarios"]["B"]
    d = B["solutions"][B["k_reco"]]["d"]
    pr = gares[["id", "nom", "prefecture", "statut", "annee_creation"]].copy()
    pr["distance_atelier_km"] = np.round(d, 1)
    pr["couverte"] = np.where(d <= res["rayon"], "oui", "non")
    pr["priorite_0_100"] = np.round(res["priorite"], 1)
    pr.sort_values("priorite_0_100", ascending=False).to_csv(dossier / "gares_priorites.csv", index=False, sep=";", encoding="utf-8-sig")
