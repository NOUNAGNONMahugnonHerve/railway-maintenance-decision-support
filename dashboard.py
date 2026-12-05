"""Tableau de bord interactif : construction des données embarquées et écriture d'un HTML autonome (hors ligne)."""
from __future__ import annotations

import json
import webbrowser
from pathlib import Path

from .config import (K_MAX, POIDS_PRIORITE, POIDS_STATUT, SCENARIOS, SCORE_STATUT, SEUIL_COUVERTURE,
                     SEUIL_ZONE_KM, STATUTS)

MODELE = Path(__file__).parent / "templates" / "dashboard.html"


def charger_modele():
    """Lit le modèle HTML/CSS/JS du tableau de bord (un seul fichier, sans dépendance externe)."""
    return MODELE.read_text(encoding="utf-8")


def construire_payload(gares, ateliers, res, audit, fichiers, rayon):
    A, B = res["scenarios"]["A"], res["scenarios"]["B"]
    ga = []
    for i, r in gares.iterrows():
        ga.append({"id": r["id"], "nom": r["nom"], "localite": r["localite"], "region": r["region"],
                   "prefecture": r["prefecture"], "commune": r["commune"],
                   "lon": round(float(r["lon"]), 6), "lat": round(float(r["lat"]), 6),
                   "statut": r["statut"], "annee": int(r["annee_creation"]), "imputee": bool(r["annee_imputee"]),
                   "age": int(r["age"]), "jours": r["jours_service"], "sanitaires": r["sanitaires"],
                   "wA": float(A["w"][i]), "wB": float(B["w"][i])})
    at = [{"id": r["id"], "nom": r["nom"], "lon": float(r["lon"]), "lat": float(r["lat"]),
           "prefecture": r["prefecture"]} for _, r in ateliers.iterrows()]
    sol = {sc: {str(k): [int(x) for x in s["sites"]] for k, s in res["scenarios"][sc]["solutions"].items()} for sc in ("A", "B")}

    traitements = {
        "etab_adresse": "Colonne vide à 100 % : supprimée",
        "toilette_type": "Recodé « Non renseigné » (absence d'information ≠ absence d'équipement)",
        "etab_jour": "Conservé manquant (gares non exploitées) ; jours comptés et ordonnés",
        "etab_creation_date": "Imputée par la gare voisine la plus proche (indicateur annee_imputee)",
    }
    apres = {"etab_adresse": "—", "toilette_type": audit["manquants_apres"]["sanitaires"],
             "etab_jour": audit["manquants_apres"]["nb_jours"], "etab_creation_date": audit["manquants_apres"]["annee_creation"]}
    manq = [{"champ": c, "avant": int(v), "apres": apres[c], "traitement": traitements[c]}
            for c, v in audit["manquants_avant"].items() if c in traitements]
    manq.append({"champ": "lignes (doublons)", "avant": audit["n_brut"], "apres": audit["n_propre"],
                 "traitement": "Doublons de même nom à moins de 100 m supprimés"})

    nat = {"etablissements": "Données · établissements (gares)", "ateliers": "Données · ateliers d'entretien",
           "dico_ateliers": "Dictionnaire de champs · ateliers", "dico_etablissements": "Dictionnaire de champs · établissements"}
    fich = [{"nom": p.name, "nature": nat[c], "lignes": int(len(df)), "colonnes": int(df.shape[1])}
            for c, (p, df) in fichiers.items()]
    n_champs_at = int(len(fichiers["dico_ateliers"][1])) if "dico_ateliers" in fichiers else 0

    sens = res["sensibilite"]
    return {
        "meta": {"date_donnees": "02/01/2025", "rayon": rayon, "seuil": SEUIL_COUVERTURE, "k_max": K_MAX,
                 "seuil_zone": SEUIL_ZONE_KM, "scenarios": SCENARIOS, "statuts": STATUTS,
                 "k_reco": {"A": A["k_reco"], "B": B["k_reco"]},
                 "poids_statut": POIDS_STATUT, "poids_prio": POIDS_PRIORITE, "score_statut": SCORE_STATUT,
                 "sens": {"k_ref": sens["k_ref"], "surcout_service_B": sens["candidats_service"]["B"]["surcout"],
                          "poids": [{"poids": p["poids"], "sites": p["sites"], "regret": p["regret"]} for p in sens["poids_service"]]}},
        "gares": ga, "ateliers": at, "solutions": sol, "mst": res["mst"],
        "qualite": {"fichiers": fich, "manquants": manq, "journal": audit["journal"],
                    "n_brut": audit["n_brut"], "n_propre": audit["n_propre"], "champs_ateliers": n_champs_at},
    }


def ecrire_tableau_de_bord(payload, chemin):
    donnees = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    Path(chemin).write_text(charger_modele().replace("__DATA__", donnees), encoding="utf-8")
    return Path(chemin)


def ouvrir_navigateur(chemin):
    """Ouvre le tableau de bord dans le navigateur par défaut."""
    url = Path(chemin).resolve().as_uri()
    try:
        ok = webbrowser.open(url)
    except Exception:
        ok = False
    print(("🌐 Tableau de bord ouvert dans le navigateur : " if ok else "🌐 Ouvrez ce fichier dans votre navigateur : ") + url)
