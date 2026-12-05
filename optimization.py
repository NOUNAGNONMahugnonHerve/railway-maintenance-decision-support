"""Localisation optimale : p-médiane exacte (MILP), évaluation, ordre de mise en service, zones sous-couvertes."""
from __future__ import annotations

import numpy as np
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix
from scipy.spatial.distance import squareform

from .config import SEUIL_ZONE_KM


def p_mediane(D, w, k, D0=None, temps_max=60):
    """
    Choisit k sites parmi m candidats pour minimiser Σ_i w_i · distance(i, atelier le plus proche).
      D  : (n, m) distances demande i → candidat j      w : (n,) poids de la demande
      D0 : (n,) distance à l'atelier DÉJÀ existant le plus proche (np.inf s'il n'y en a aucun)
    Retourne (indices des sites, valeur de l'objectif, optimalité prouvée ?).
    """
    n, m = D.shape
    D0 = np.full(n, np.inf) if D0 is None else np.asarray(D0, float)
    fin = np.isfinite(D0)
    zi = {i: m + n * m + t for t, i in enumerate(np.where(fin)[0])}
    nv = m + n * m + len(zi)
    c = np.concatenate([np.zeros(m), (w[:, None] * D).ravel(), (w * D0)[fin]])

    # (1) chaque demande est affectée à un site neuf ou à un atelier existant
    r, cl, v = [], [], []
    for i in range(n):
        for j in range(m):
            r.append(i); cl.append(m + i * m + j); v.append(1.0)
        if i in zi:
            r.append(i); cl.append(zi[i]); v.append(1.0)
    A_aff = coo_matrix((v, (r, cl)), shape=(n, nv)).tocsr()
    # (2) on n'affecte qu'à un site ouvert : x_ij ≤ y_j
    ii, jj = np.meshgrid(np.arange(n), np.arange(m), indexing="ij")
    ligne = (ii * m + jj).ravel()
    A_ouv = coo_matrix((np.r_[np.ones(n * m), -np.ones(n * m)],
                        (np.r_[ligne, ligne], np.r_[m + ligne, jj.ravel()])), shape=(n * m, nv)).tocsr()
    # (3) exactement k sites neufs
    A_k = coo_matrix((np.ones(m), (np.zeros(m, int), np.arange(m))), shape=(1, nv)).tocsr()

    res = milp(c, constraints=[LinearConstraint(A_aff, 1, 1),
                               LinearConstraint(A_ouv, -np.inf, 0),
                               LinearConstraint(A_k, k, k)],
               integrality=np.r_[np.ones(m), np.zeros(nv - m)], bounds=Bounds(0, 1),
               options={"time_limit": temps_max})
    if res.x is None:
        raise RuntimeError("Le solveur n'a pas trouvé de solution : " + str(res.message))
    sites = [int(j) for j in np.where(res.x[:m] > 0.5)[0]]
    return sites, float(res.fun), bool(res.status == 0)


def evaluer(D_all, w, sites, D0, R):
    """Distance de chaque gare à l'atelier le plus proche (existant ou proposé) et indicateurs."""
    n = len(w)
    d = np.full(n, np.inf) if D0 is None else np.asarray(D0, float).copy()
    aff = np.full(n, -1)
    if len(sites):
        Ds = D_all[:, sites]
        j = Ds.argmin(axis=1)
        ds = Ds[np.arange(n), j]
        mieux = ds < d
        d = np.where(mieux, ds, d)
        aff = np.where(mieux, np.array(sites)[j], -1)
    dem = w > 0
    sw = w[dem].sum()
    fini = np.isfinite(d)
    return {
        "d": d, "aff": aff,
        "moyenne": float((w[dem] * d[dem]).sum() / sw) if fini[dem].all() else None,
        "maximum": float(d[dem].max()) if fini[dem].all() else None,
        "couverture": float(w[dem & (d <= R)].sum() / sw),
        "couverture_gares": float((d <= R).mean()),
        "n_eloignees": int((dem & (d > R)).sum()),
    }


def ordonner_sites(sites, D_all, w, D0, w_prio=None):
    """
    Ordre de mise en service des sites d'un plan. À chaque étape on ajoute le site qui réduit le plus
    la distance pondérée, en traitant d'abord la demande prioritaire w_prio (les gares EN SERVICE),
    puis la demande totale w : on équipe d'abord le réseau exploité, ensuite on étend.
    """
    n = len(w)
    w_prio = w if w_prio is None else w_prio
    d = np.full(n, np.inf) if D0 is None else np.asarray(D0, float).copy()
    restants, ordre = list(sites), []
    while restants:
        val = [(round(float((w_prio * np.minimum(d, D_all[:, s])).sum()), 6),
                float((w * np.minimum(d, D_all[:, s])).sum())) for s in restants]
        s = restants.pop(min(range(len(val)), key=lambda i: val[i]))
        ordre.append(s)
        d = np.minimum(d, D_all[:, s])
    return ordre


def glouton(D_all, w, k, D0):
    """Heuristique gloutonne (point de comparaison avec l'optimum exact)."""
    n = len(w)
    d = np.full(n, np.inf) if D0 is None else np.asarray(D0, float).copy()
    sites = []
    for _ in range(k):
        val = [(w * np.minimum(d, D_all[:, j])).sum() if j not in sites else np.inf for j in range(D_all.shape[1])]
        j = int(np.argmin(val))
        sites.append(j)
        d = np.minimum(d, D_all[:, j])
    return sites


def zones_non_couvertes(gares, d, w, R, D_all):
    """Regroupe les gares hors rayon d'intervention en zones (chaînage simple, seuil SEUIL_ZONE_KM)."""
    idx = np.where((w > 0) & (d > R))[0]
    if len(idx) == 0:
        return []
    if len(idx) == 1:
        lab = np.array([1])
    else:
        lab = fcluster(linkage(squareform(D_all[np.ix_(idx, idx)], checks=False), "single"),
                       t=SEUIL_ZONE_KM, criterion="distance")
    zones = []
    for z in sorted(set(lab)):
        mem = idx[lab == z]
        prefs = gares.iloc[mem]["prefecture"].value_counts()
        zones.append({
            "gares": [gares.iloc[i]["nom"] for i in mem],
            "n": int(len(mem)),
            "prefectures": [str(p) for p in prefs.index[:2]],
            "lat": float(gares.iloc[mem]["lat"].mean()), "lon": float(gares.iloc[mem]["lon"].mean()),
            "dist_min": float(d[mem].min()) if np.isfinite(d[mem]).all() else None,
            "dist_max": float(d[mem].max()) if np.isfinite(d[mem]).all() else None,
        })
    return sorted(zones, key=lambda z: -z["n"])
