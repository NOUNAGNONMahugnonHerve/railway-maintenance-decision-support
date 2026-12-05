"""Nettoyage des fichiers : valeurs manquantes, géométrie, statuts, doublons, imputation."""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from .config import (ANNEE_REFERENCE, BBOX_TOGO, DOUBLON_KM, JOURS, JOURS_ABR, MANQUANTS, RE_POINT, RE_PREFIXE)
from .geo import matrice_distances


def est_manquant(serie):
    s = serie.astype("string").str.strip().str.lower()
    return serie.isna() | s.isin(MANQUANTS)


def parse_point(s):
    m = RE_POINT.search(str(s))
    return (float(m.group(1)), float(m.group(2))) if m else (np.nan, np.nan)


def parse_ensemble(s):
    """'{A,B}' -> ['A', 'B'] ; valeur manquante -> []"""
    if s is None or (isinstance(s, float) and np.isnan(s)) or pd.isna(s):
        return []
    return [x.strip() for x in str(s).strip().strip("{}").split(",") if x.strip()]


def titre(t):
    """Majuscule initiale sur chaque mot (tirets et apostrophes conservés)."""
    return re.sub(r"[^\W\d_]+", lambda m: m.group(0).capitalize(), str(t).strip())


def nom_court(s):
    return titre(RE_PREFIXE.sub("", str(s).strip()))


def statut_simplifie(ensemble):
    e = {x.lower() for x in ensemble}
    if "construit et utilise" in e:
        return "En service"
    if "abandonne" in e:
        return "Abandonné"          # « fermé et abandonné » → abandonné
    if "ferme" in e:
        return "Fermé"
    if "autre" in e:
        return "Autre / indéterminé"
    return "Non renseigné"


def nettoyer_etablissements(brut):
    """Nettoie le fichier des établissements ferroviaires. Retourne (gares, audit)."""
    df = brut.copy()
    df.columns = [c.strip() for c in df.columns]
    audit = {"n_brut": int(len(df)), "n_colonnes_brut": int(df.shape[1]), "journal": []}
    log = audit["journal"].append

    # 3.1 valeurs manquantes déguisées -> NaN, puis bilan avant traitement
    for c in df.columns:
        df[c] = df[c].astype("string").str.strip()
        df[c] = df[c].mask(est_manquant(df[c]))
    audit["manquants_avant"] = {c: int(df[c].isna().sum()) for c in df.columns}
    log("Valeurs « N/a », « N.a. », « NSP », « Nsp » et chaînes vides converties en valeurs manquantes.")

    # 3.2 colonnes entièrement vides -> supprimées
    vides = [c for c in df.columns if df[c].isna().all()]
    df = df.drop(columns=vides)
    audit["colonnes_supprimees"] = vides
    for c in vides:
        log(f"Colonne « {c} » vide à 100 % : supprimée.")

    # 3.3 géométrie WKT -> lon / lat, contrôle de cohérence
    xy = df["geometry"].apply(parse_point)
    df["lon"] = [p[0] for p in xy]
    df["lat"] = [p[1] for p in xy]
    lo0, lo1, la0, la1 = BBOX_TOGO
    ok = df["lon"].between(lo0, lo1) & df["lat"].between(la0, la1)
    audit["coordonnees_invalides"] = int((~ok).sum())
    if (~ok).any():
        log(f"{int((~ok).sum())} ligne(s) aux coordonnées absentes ou hors du Togo : écartée(s).")
    df = df[ok].copy()

    # 3.4 libellés
    df["nom"] = df["etab_nom"].fillna("").apply(nom_court)
    df["localite"] = df["nom_localite"].fillna("").apply(titre)
    for c, n in [("region_nom_bdd", "region"), ("prefecture_nom_bdd", "prefecture"),
                 ("commune_nom_bdd", "commune"), ("canton_nom_bdd", "canton")]:
        df[n] = df[c].fillna("Non renseigné").str.strip()
    log("Noms normalisés (préfixe « Gare ferroviaire de » retiré, casse harmonisée).")

    # 3.5 statut : champ à valeurs multiples {A,B} -> statut unique hiérarchisé
    ens = df["activite_statut"].apply(parse_ensemble)
    df["statut_brut"] = ens.apply(lambda e: " + ".join(e) if e else "Non renseigné")
    df["statut"] = ens.apply(statut_simplifie)
    log("Statut multi-valeurs ramené à 4 modalités (En service, Fermé, Abandonné, Autre) ; « Fermé + Abandonné » = Abandonné.")

    cat = df["activite_categorie"].apply(parse_ensemble)
    df["categorie"] = cat.apply(lambda e: " + ".join(titre(x) if x.lower() != "autre" else "Autre" for x in e) if e else "Non renseigné")

    # 3.6 jours d'ouverture : ordre canonique, comptage, libellé
    def jours(s):
        e = {x.lower() for x in parse_ensemble(s)}
        return [j for j in JOURS if j.lower() in e]
    jl = df["etab_jour"].apply(jours)
    df["nb_jours"] = jl.apply(lambda l: len(l) if l else np.nan)
    df["jours_service"] = jl.apply(lambda l: ("7 j/7" if len(l) == 7 else ", ".join(JOURS_ABR[JOURS.index(j)] for j in l)) if l else "Non renseigné")
    log("Jours d'ouverture réordonnés (Lundi→Dimanche) et comptés ; casse des jours harmonisée.")

    # 3.7 sanitaires
    tt = df["toilette_type"].apply(parse_ensemble)
    df["sanitaires"] = tt.apply(lambda e: " + ".join(e) if e else "Non renseigné")
    log("Équipements sanitaires : « N.a. » conservé comme « Non renseigné » (absence d'information, pas d'équipement).")

    # 3.8 année de création
    df["annee_creation"] = pd.to_numeric(df["etab_creation_date"], errors="coerce")
    df["annee_imputee"] = False

    # 3.9 doublons (même nom, < 100 m)
    df = df.reset_index(drop=True)
    d = matrice_distances(df, df)
    a_suppr, paires = set(), []
    for i in range(len(df)):
        for j in range(i + 1, len(df)):
            if d[i, j] < DOUBLON_KM and df.loc[i, "nom"].lower() == df.loc[j, "nom"].lower():
                ni = df.loc[i].notna().sum()
                nj = df.loc[j].notna().sum()
                sup = j if ni >= nj else i
                a_suppr.add(sup)
                paires.append((df.loc[i, "nom"], round(float(d[i, j]) * 1000)))
    audit["doublons"] = [{"nom": n, "ecart_m": m} for n, m in paires]
    for n, m in paires:
        log(f"Doublon supprimé : « {n} » (deux enregistrements distants de {m} m).")
    df = df.drop(index=list(a_suppr)).reset_index(drop=True)

    # 3.10 imputation de l'année manquante par la gare voisine la plus proche
    d = matrice_distances(df, df)
    connus = np.where(df["annee_creation"].notna())[0]
    for i in np.where(df["annee_creation"].isna())[0]:
        j = connus[np.argmin(d[i, connus])]
        df.loc[i, "annee_creation"] = df.loc[j, "annee_creation"]
        df.loc[i, "annee_imputee"] = True
        log(f"Année de création de « {df.loc[i, 'nom']} » imputée ({int(df.loc[j, 'annee_creation'])}) à partir de la gare voisine « {df.loc[j, 'nom']} » ({d[i, j]:.1f} km).")
    audit["imputations"] = int(df["annee_imputee"].sum())
    df["annee_creation"] = df["annee_creation"].astype(int)
    df["age"] = ANNEE_REFERENCE - df["annee_creation"]

    # 3.11 identifiants (du sud au nord)
    df = df.sort_values(["lat", "lon"]).reset_index(drop=True)
    df["id"] = [f"G{i + 1:02d}" for i in range(len(df))]
    df["id_source"] = df["FID"].fillna("").astype(str)
    cols = ["id", "nom", "localite", "region", "prefecture", "commune", "canton", "lon", "lat",
            "statut", "statut_brut", "categorie", "annee_creation", "annee_imputee", "age",
            "nb_jours", "jours_service", "sanitaires", "id_source"]
    gares = df[cols].copy()

    # bilan après traitement (sur les champs analytiques)
    audit["n_propre"] = int(len(gares))
    audit["manquants_apres"] = {
        "annee_creation": int(gares["annee_creation"].isna().sum()),
        "nb_jours": int(gares["nb_jours"].isna().sum()),
        "sanitaires": int((gares["sanitaires"] == "Non renseigné").sum()),
        "statut": int((gares["statut"] == "Non renseigné").sum()),
        "lon/lat": int(gares[["lon", "lat"]].isna().sum().sum()),
    }
    return gares, audit


def nettoyer_ateliers(brut):
    """Nettoie le fichier des ateliers d'entretien. Retourne un tableau (éventuellement vide)."""
    colonnes = ["id", "nom", "localite", "region", "prefecture", "lon", "lat", "batiment", "probleme"]
    if brut is None or len(brut) == 0 or "geometry" not in brut.columns:
        return pd.DataFrame(columns=colonnes)
    df = brut.copy()
    df.columns = [c.strip() for c in df.columns]
    for c in df.columns:
        df[c] = df[c].astype("string").str.strip()
        df[c] = df[c].mask(est_manquant(df[c]))
    xy = df["geometry"].apply(parse_point)
    df["lon"] = [p[0] for p in xy]
    df["lat"] = [p[1] for p in xy]
    lo0, lo1, la0, la1 = BBOX_TOGO
    df = df[df["lon"].between(lo0, lo1) & df["lat"].between(la0, la1)].copy()
    get = lambda c: df[c] if c in df.columns else pd.Series([pd.NA] * len(df), index=df.index)
    out = pd.DataFrame({
        "nom": get("etab_nom").fillna("Atelier sans nom").apply(titre),
        "localite": get("nom_localite").fillna("").apply(titre),
        "region": get("region_nom_bdd").fillna("Non renseigné"),
        "prefecture": get("prefecture_nom_bdd").fillna("Non renseigné"),
        "lon": df["lon"], "lat": df["lat"],
        "batiment": get("batiment").fillna("Non renseigné"),
        "probleme": get("pb").fillna("Non renseigné"),
    }).drop_duplicates(subset=["nom", "lon", "lat"]).reset_index(drop=True)
    out.insert(0, "id", [f"A{i + 1:02d}" for i in range(len(out))])
    return out[colonnes]
