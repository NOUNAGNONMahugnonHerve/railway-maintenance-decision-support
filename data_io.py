"""Lecture des CSV et identification automatique de leur nature (données, dictionnaires)."""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd


def lire_csv(chemin):
    """Lit un CSV en texte brut (séparateur et encodage détectés) pour ne rien altérer."""
    for enc in ("utf-8-sig", "latin-1"):
        try:
            return pd.read_csv(chemin, sep=None, engine="python", encoding=enc,
                               dtype=str, keep_default_na=False)
        except UnicodeDecodeError:
            continue
        except pd.errors.EmptyDataError:
            return pd.DataFrame()
    raise ValueError(f"Impossible de lire {chemin}")


def identifier_fichiers(dossier):
    """Classe chaque CSV : données d'établissements, données d'ateliers ou dictionnaires de champs."""
    trouves = {}
    for p in sorted(Path(dossier).glob("*.csv")):
        df = lire_csv(p)
        cols = {str(c).strip().lower() for c in df.columns}
        nom = p.name.lower()
        atelier = "atelier" in nom
        if "nom du champ" in cols:
            champs = set(df.iloc[:, 1].astype(str).str.strip())
            atelier = atelier or "batiment" in champs
            cle = "dico_ateliers" if atelier else "dico_etablissements"
        else:
            atelier = atelier or "batiment" in cols
            cle = "ateliers" if atelier else "etablissements"
        # en cas de doublons de fichiers, on garde le plus volumineux
        if cle not in trouves or len(df) > len(trouves[cle][1]):
            trouves[cle] = (p, df)
    return trouves


def trouver_dossier(arg=None):
    """Retourne (dossier, fichiers identifiés). Sans argument : dossier courant, puis data/raw du dépôt, puis ./data, ./donnees."""
    racine = Path(__file__).resolve().parent.parent
    candidats = [Path(arg)] if arg else [Path.cwd(), racine / "data" / "raw", Path.cwd() / "data" / "raw",
                                         Path.cwd() / "data", Path.cwd() / "donnees"]
    for c in candidats:
        if c.is_dir():
            f = identifier_fichiers(c)
            if "etablissements" in f:
                return c, f
    sys.exit("❌ Aucun fichier de données d'établissements trouvé. Placez les CSV dans data/raw/ "
             "ou utilisez --dossier chemin/vers/les/csv")
