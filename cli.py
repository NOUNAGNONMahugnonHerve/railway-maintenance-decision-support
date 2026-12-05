"""Interface en ligne de commande : nettoyage -> analyse -> exports -> tableau de bord (ouvert dans le navigateur)."""
from __future__ import annotations

import argparse
from pathlib import Path

from .analysis import analyser
from .cleaning import nettoyer_ateliers, nettoyer_etablissements
from .config import RAYON_DEFAUT_KM, SCENARIOS
from .dashboard import construire_payload, ecrire_tableau_de_bord, ouvrir_navigateur
from .data_io import trouver_dossier
from .exports import exporter_csv


def main(argv=None):
    ap = argparse.ArgumentParser(prog="railway_decision",
                                 description="Aide à la décision · maintenance des infrastructures ferroviaires")
    ap.add_argument("--dossier", help="dossier contenant les CSV (défaut : dossier courant, puis data/raw)")
    ap.add_argument("--sortie", default="output", help="dossier de sortie (défaut : ./output)")
    ap.add_argument("--rayon", type=float, default=RAYON_DEFAUT_KM, help="rayon d'intervention d'un atelier, en km")
    ap.add_argument("--figures", action="store_true", help="exporte aussi les figures PNG (nécessite matplotlib)")
    ap.add_argument("--no-browser", action="store_true", help="ne pas ouvrir le navigateur")
    a = ap.parse_args(argv)

    print("━" * 78)
    print(" GEOSPATIAL DECISION-SUPPORT SYSTEM FOR RAILWAY MAINTENANCE INFRASTRUCTURE")
    print("━" * 78)
    dossier, fichiers = trouver_dossier(a.dossier)
    sortie = Path(a.sortie)
    sortie.mkdir(parents=True, exist_ok=True)
    print(f"\n[1/5] Lecture des fichiers dans : {dossier}")
    for c, (p, df) in fichiers.items():
        print(f"      · {c:<22} {p.name}  ({len(df)} lignes × {df.shape[1]} colonnes)")

    print("\n[2/5] Nettoyage des données")
    gares, audit = nettoyer_etablissements(fichiers["etablissements"][1])
    ateliers = nettoyer_ateliers(fichiers["ateliers"][1]) if "ateliers" in fichiers else nettoyer_ateliers(None)
    for ligne in audit["journal"]:
        print("      ✓", ligne)
    print(f"      → {audit['n_brut']} lignes brutes → {len(gares)} gares uniques ; {len(ateliers)} atelier(s) localisé(s)")

    print("\n[3/5] Distances, optimisation (p-médiane exacte) et analyses de sensibilité")
    res = analyser(gares, ateliers, a.rayon)
    for sc in ("A", "B"):
        s = res["scenarios"][sc]
        k = s["k_reco"]
        sol = s["solutions"][k]
        print(f"      Scénario {sc} ({SCENARIOS[sc]}) : {k} ateliers recommandés → "
              f"{', '.join(gares.iloc[j]['nom'] for j in sol['sites'])}")
        print(f"         couverture {100 * sol['couverture']:.0f} % à {a.rayon:g} km · "
              f"distance moyenne {sol['moyenne']:.1f} km · maximale {sol['maximum']:.1f} km")

    print("\n[4/5] Exports")
    exporter_csv(gares, ateliers, res, sortie)
    print(f"      ✓ CSV nettoyés et plans dans {sortie.resolve()}")
    if a.figures:
        from .figures import generer_figures          # matplotlib n'est requis qu'avec --figures
        figs = generer_figures(gares, ateliers, res, audit, sortie / "figures")
        print(f"      ✓ {len(figs)} figures dans {(sortie / 'figures').resolve()}")

    print("\n[5/5] Tableau de bord")
    html = ecrire_tableau_de_bord(construire_payload(gares, ateliers, res, audit, fichiers, a.rayon),
                                  sortie / "tableau_de_bord_ferroviaire.html")
    print(f"      ✓ {html.resolve()}")
    if not a.no_browser:
        ouvrir_navigateur(html)
    print("\nTerminé.")
    return res
