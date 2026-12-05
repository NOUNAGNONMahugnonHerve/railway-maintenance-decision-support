# Geospatial Decision-Support System for Railway Maintenance Infrastructure

**Exact p-Median Location–Allocation of Train Maintenance Workshops**

*Système intelligent d'aide à la décision pour la maintenance et l'organisation des infrastructures ferroviaires (Togo) — projet de datachallenge.*

Le projet répond à la question : **comment exploiter les données disponibles pour évaluer la répartition des infrastructures ferroviaires et améliorer l'organisation de la maintenance ?** Il nettoie les données, calcule les distances gares ↔ ateliers, résout *exactement* un problème de localisation (p-médiane) et produit un **tableau de bord interactif** qui s'ouvre automatiquement dans le navigateur.

| Synthèse | Carte & ateliers |
|---|---|
| ![Synthèse](docs/img/dashboard-synthese.png) | ![Carte](docs/img/dashboard-carte.png) |

## Résultats principaux

Rayon d'intervention de 40 km (hypothèse réglable), 52 gares uniques après nettoyage de 53 lignes brutes :

| Scénario | Ateliers | Sites recommandés | Couverture | Distance moyenne | Distance max. |
|---|---:|---|---:|---:|---:|
| **A** · réseau en service (10 gares) | 2 | Bè, Yobo | 100 % | 9,9 km | 29,0 km |
| **B** · réseau complet pondéré (52 gares) | 5 | Akodessewa, Yobo, Datcha, Amoussoukope, Tchare Baou | 97 % | 16,3 km | 47,3 km |

- 10 gares sur 52 seulement sont en service, toutes en région Maritime ; 81 % du réseau est à l'arrêt.
- Les deux premiers ateliers (pôle de Lomé et pôle de Yobo) sont communs aux deux scénarios : décisions « sans regret ».
- Une zone reste hors rayon avec 5 ateliers : Notse et Agbatitoe (préfecture de Haho), à 47 km au plus.
- Limiter les ateliers aux gares en service augmenterait la distance pondérée de 131 % (scénario B).

## Fonctionnalités

- **Lecture automatique** des CSV : le code reconnaît les données et les dictionnaires de champs d'après leur contenu.
- **Nettoyage documenté** : valeurs manquantes déguisées (`N/a`, `N.a.`, `NSP`), colonne vide supprimée, géométrie WKT convertie en longitude/latitude avec contrôle d'emprise, statuts multi-valeurs ramenés à un statut unique, doublons fusionnés, année manquante imputée par la gare voisine (indicateur conservé).
- **Distances** par la formule de haversine ; atelier le plus proche, gares éloignées, zones à couverture insuffisante.
- **Optimisation exacte** (programmation linéaire en nombres entiers, solveur HiGHS via `scipy.optimize.milp`) : localisation de 1 à 8 ateliers, avec ordre de mise en service.
- **Ateliers existants** pris en compte s'ils sont fournis (le modèle ne propose alors que des ateliers complémentaires).
- **Analyses de sensibilité** : poids de la demande, rayon d'intervention, sites candidats, comparaison avec une heuristique gloutonne.
- **Indice de priorité d'intervention** par gare (0–100).
- **Tableau de bord HTML autonome**, sans connexion internet : carte avec zoom, mode simulation (placer ses propres ateliers), tableau triable, export CSV.

## Démarrage rapide

```bash
git clone <url-du-depot>
cd railway-maintenance-decision-support
python -m venv .venv && source .venv/bin/activate      # Windows : .venv\Scripts\activate
pip install -r requirements.txt
python main.py                                          # ouvre le tableau de bord dans le navigateur
```

Équivalents : `python -m railway_decision` ou, après `pip install .`, la commande `railway-decision`.

### Options

| Option | Rôle | Défaut |
|---|---|---|
| `--dossier CHEMIN` | dossier contenant les CSV | dossier courant, puis `data/raw` |
| `--sortie CHEMIN` | dossier de sortie | `./output` |
| `--rayon KM` | rayon d'intervention d'un atelier | 40 |
| `--figures` | exporte aussi les figures PNG (matplotlib) | non |
| `--no-browser` | n'ouvre pas le navigateur | non |

### Fichiers produits dans `output/`

`tableau_de_bord_ferroviaire.html` · `etablissements_nettoyes.csv` · `plans_implantation.csv` · `gares_priorites.csv` · `figures/` (avec `--figures`)

## Structure du dépôt

```
.
├── main.py                       point d'entrée
├── railway_decision/
│   ├── config.py                 paramètres et hypothèses (rayon, poids, seuils)
│   ├── data_io.py                lecture et identification des CSV
│   ├── cleaning.py               nettoyage, doublons, imputation
│   ├── geo.py                    distances (haversine)
│   ├── optimization.py           p-médiane exacte, évaluation, ordre, zones
│   ├── analysis.py               scénarios A/B, k recommandé, priorités, robustesse
│   ├── dashboard.py              données embarquées + écriture du HTML + ouverture navigateur
│   ├── templates/dashboard.html  tableau de bord (HTML/CSS/JS, un seul fichier)
│   ├── exports.py                exports CSV
│   ├── figures.py                figures PNG (optionnel)
│   └── cli.py                    ligne de commande
├── tests/                        23 tests (unitaires et intégration)
├── data/raw/                     CSV du datachallenge
├── docs/                         rapport, présentation Beamer, tableau de bord (index.html)
└── .github/workflows/ci.yml      intégration continue
```

## Méthode en bref

On choisit *k* gares-candidates pour minimiser Σ *wᵢ* · *d*(*i*, atelier le plus proche), où *wᵢ* est la demande de maintenance de la gare *i*.

- **Scénario A** : seules les gares en service comptent (*w* = 1).
- **Scénario B** : toutes les gares, pondérées (en service 3, fermée ou autre 1,5, abandonnée 1).
- **Nombre recommandé** : plus petit *k* couvrant au moins 95 % de la demande dans le rayon d'intervention.
- **Priorité** : 50 % distance à l'atelier + 30 % statut d'exploitation + 20 % ancienneté (heuristique non calibrée).

Tous les paramètres sont dans `railway_decision/config.py`.

## Données

Le fichier de données contient 53 lignes (14 champs) décrivant les gares. Les deux autres CSV sont des dictionnaires de champs ; **le fichier « ateliers » ne contient que son dictionnaire, sans enregistrement**. Le dépôt propose donc des implantations « table rase ». Pour utiliser de vrais ateliers, voir [`data/README.md`](data/README.md).

## Tests

```bash
python -m unittest discover -s tests -v
```

Les tests couvrent la distance, le nettoyage, l'optimalité de la p-médiane (comparée à la force brute), la prise en compte d'ateliers existants, les zones sous-couvertes et le pipeline complet sur les vraies données.

## Documents

- [`docs/rapport_maintenance_ferroviaire.pdf`](docs/rapport_maintenance_ferroviaire.pdf) : rapport technique (19 pages).
- [`docs/presentation_beamer.pdf`](docs/presentation_beamer.pdf) : présentation (10 diapositives).
- [`docs/index.html`](docs/index.html) : tableau de bord exporté. Activez GitHub Pages sur le dossier `/docs` pour le publier en ligne.

Ces documents ont été rédigés avant la découpe du code en modules : l'ancien script unique s'y appelle `ferroviaire_decision.py` et écrit dans `sortie/`. Dans ce dépôt, utilisez `python main.py` (sortie dans `output/`).

## Limites

- Distances à vol d'oiseau, inférieures aux distances ferroviaires réelles.
- Sites candidats limités aux gares existantes.
- Rayon, poids et indice de priorité sont des hypothèses de décision à valider avec l'exploitant.
- Aucune donnée de trafic, d'état des voies, de matériel roulant ni de coûts.

## Licence

[MIT](LICENSE) © 2026 Nounagnon Mahugnon Hervé
