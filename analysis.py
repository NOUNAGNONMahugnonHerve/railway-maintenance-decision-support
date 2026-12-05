"""Analyse complète : scénarios A/B, nombre d'ateliers recommandé, priorités, robustesse."""
from __future__ import annotations

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import minimum_spanning_tree

from .config import (K_MAX, POIDS_PRIORITE, POIDS_STATUT, RAYON_DEFAUT_KM, SCORE_STATUT, SEUIL_COUVERTURE)
from .geo import matrice_distances
from .optimization import evaluer, glouton, ordonner_sites, p_mediane, zones_non_couvertes


def poids_scenario(gares, scen, poids_service=None):
    if scen == "A":
        return (gares["statut"] == "En service").astype(float).values
    p = dict(POIDS_STATUT)
    if poids_service is not None:
        p["En service"] = poids_service
    return gares["statut"].map(p).astype(float).values


def k_recommande(solutions, seuil=SEUIL_COUVERTURE):
    for k in sorted(solutions):
        if solutions[k]["couverture"] >= seuil:
            return k
    return max(solutions)


def analyser(gares, ateliers, rayon=RAYON_DEFAUT_KM):
    n = len(gares)
    D = matrice_distances(gares, gares)
    D0 = None
    if len(ateliers):
        D0 = matrice_distances(gares, ateliers).min(axis=1)
    res = {"D": D, "D0": D0, "rayon": rayon, "scenarios": {}}

    for scen in ("A", "B"):
        w = poids_scenario(gares, scen)
        dem = np.where(w > 0)[0]
        sols = {}
        for k in range(1, K_MAX + 1):
            sites, obj, opt = p_mediane(D[dem], w[dem], k, None if D0 is None else D0[dem])
            sites = ordonner_sites(sites, D, w, D0, poids_scenario(gares, "A"))
            ev = evaluer(D, w, sites, D0, rayon)
            gl = glouton(D, w, k, D0)
            obj_gl = float((w * evaluer(D, w, gl, D0, rayon)["d"]).sum())
            sols[k] = {"sites": sites, "objectif": obj, "optimal": opt, "ecart_glouton": obj_gl / obj - 1 if obj > 0 else 0.0,
                       **{x: ev[x] for x in ("moyenne", "maximum", "couverture", "couverture_gares", "n_eloignees")},
                       "d": ev["d"], "aff": ev["aff"]}
        kr = k_recommande(sols)
        res["scenarios"][scen] = {"w": w, "solutions": sols, "k_reco": kr}

    # situation actuelle (ateliers recensés uniquement)
    for scen in ("A", "B"):
        w = res["scenarios"][scen]["w"]
        ev = evaluer(D, w, [], D0, rayon)
        res["scenarios"][scen]["actuel"] = {x: ev[x] for x in ("moyenne", "maximum", "couverture", "couverture_gares", "n_eloignees")}
        res["scenarios"][scen]["actuel"]["d"] = ev["d"]

    # zones sous-couvertes : situation actuelle et plan recommandé
    for scen in ("A", "B"):
        sc = res["scenarios"][scen]
        sc["zones_actuel"] = zones_non_couvertes(gares, sc["actuel"]["d"], sc["w"], rayon, D)
        sc["zones_k"] = {k: zones_non_couvertes(gares, s["d"], sc["w"], rayon, D) for k, s in sc["solutions"].items()}

    # indice de priorité d'intervention (plan recommandé, scénario B)
    sc = res["scenarios"]["B"]
    d = sc["solutions"][sc["k_reco"]]["d"]
    dn = np.minimum(d / max(d.max(), 1e-9), 1.0)
    age = gares["age"].astype(float).values
    an = age / age.max()
    st = gares["statut"].map(SCORE_STATUT).values
    P = POIDS_PRIORITE
    res["priorite"] = 100 * (P["distance"] * dn + P["statut"] * st + P["anciennete"] * an)

    # liaisons indicatives (arbre couvrant minimal)
    T = minimum_spanning_tree(csr_matrix(D)).tocoo()
    res["mst"] = [[int(i), int(j)] for i, j in zip(T.row, T.col)]

    res["sensibilite"] = sensibilites(gares, D, D0, rayon, res["scenarios"]["B"]["k_reco"])
    return res


def sensibilites(gares, D, D0, rayon, k_ref):
    """Robustesse du plan : poids de la demande, rayon d'intervention, candidats restreints."""
    out = {}
    kB = k_ref
    out["k_ref"] = kB
    # 1. poids accordé aux gares en service : le plan change-t-il, et quel regret si on se trompe de poids ?
    wref = poids_scenario(gares, "B", 3)
    s_ref, o_ref, _ = p_mediane(D, wref, kB, D0)
    lignes = []
    for wa in (1, 2, 3, 5, 10):
        w = poids_scenario(gares, "B", wa)
        s, _, _ = p_mediane(D, w, kB, D0)
        ev = evaluer(D, w, s, D0, rayon)
        obj_sous_ref = float((wref * evaluer(D, wref, s, D0, rayon)["d"]).sum())   # plan évalué avec les poids de référence
        lignes.append({
            "poids": wa, "sites": [gares.iloc[i]["nom"] for i in sorted(s)],
            "couv_service": float(evaluer(D, poids_scenario(gares, "A"), s, D0, rayon)["couverture"]),
            "couverture": ev["couverture"],
            "regret": obj_sous_ref / o_ref - 1,                                     # perte vs plan optimal de référence
            "ecart_km": float(np.mean([D[i, s_ref].min() for i in s]))})            # écart moyen de localisation
    out["poids_service"] = lignes
    # 2. rayon d'intervention : couverture et k nécessaire
    rayons = (20, 30, 40, 50, 60, 80)
    tab = {}
    for scen in ("A", "B"):
        w = poids_scenario(gares, scen)
        dem = np.where(w > 0)[0]
        sols = {k: p_mediane(D[dem], w[dem], k, None if D0 is None else D0[dem])[0] for k in range(1, K_MAX + 1)}
        tab[scen] = {R: {k: evaluer(D, w, s, D0, R)["couverture"] for k, s in sols.items()} for R in rayons}
    out["rayons"] = {"valeurs": list(rayons), "tab": tab,
                     "k_min": {scen: {R: next((k for k in range(1, K_MAX + 1) if tab[scen][R][k] >= SEUIL_COUVERTURE), None) for R in rayons} for scen in tab}}
    # 3. candidats restreints aux gares en service
    srv = np.where(gares["statut"] == "En service")[0]
    out["candidats_service"] = {}
    for scen in ("A", "B"):
        w = poids_scenario(gares, scen)
        dem = np.where(w > 0)[0]
        k = kB
        s_lib, o_lib, _ = p_mediane(D[dem], w[dem], k, None if D0 is None else D0[dem])
        s_res, o_res, _ = p_mediane(D[np.ix_(dem, srv)], w[dem], k, None if D0 is None else D0[dem])
        s_res = [int(srv[i]) for i in s_res]
        out["candidats_service"][scen] = {
            "k": k, "surcout": o_res / o_lib - 1 if o_lib > 0 else 0.0,
            "sites_libres": [gares.iloc[i]["nom"] for i in s_lib], "sites_service": [gares.iloc[i]["nom"] for i in s_res]}
    return out
