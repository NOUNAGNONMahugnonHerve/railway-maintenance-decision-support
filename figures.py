"""Figures PNG (optionnel, nécessite matplotlib)."""
from __future__ import annotations

from pathlib import Path

import numpy as np

from .config import K_MAX, SEUIL_COUVERTURE, STATUTS


def generer_figures(gares, ateliers, res, audit, dossier):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Ellipse
    from matplotlib.lines import Line2D

    dossier = Path(dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Inter", "DejaVu Sans"],
                         "axes.spines.top": False, "axes.spines.right": False, "axes.titleweight": "bold",
                         "axes.titlesize": 11, "axes.labelsize": 9.5, "xtick.labelsize": 9, "ytick.labelsize": 9,
                         "savefig.dpi": 200, "figure.dpi": 100, "axes.edgecolor": "#8a94a3", "axes.grid": False})
    COUL = {"En service": "#0f9d6e", "Abandonné": "#7b8794", "Fermé": "#e08a1e", "Autre / indéterminé": "#8e5bd0", "Non renseigné": "#b8c0cc"}
    MARQ = {"En service": "o", "Abandonné": "o", "Fermé": "^", "Autre / indéterminé": "D", "Non renseigné": "s"}
    WC = ["#1f5fbf", "#e08a1e", "#8e5bd0", "#0f9d6e", "#d6336c", "#0891b2", "#a16207", "#4d7c0f"]
    kmlat, kmlon = 110.574, 111.320 * np.cos(np.radians(gares["lat"].mean()))
    A, B = res["scenarios"]["A"], res["scenarios"]["B"]
    R = res["rayon"]
    sorties = {}

    def sauver(fig, nom):
        p = dossier / nom
        fig.savefig(p, bbox_inches="tight", facecolor="white")
        plt.close(fig)
        sorties[nom] = p

    def fond_carte(ax, pad=0.1):
        ax.set_aspect(kmlat / kmlon * 1.0 if False else 1 / np.cos(np.radians(gares["lat"].mean())))
        ax.set_xlim(gares["lon"].min() - pad - 0.35, gares["lon"].max() + pad + 0.35)
        ax.set_ylim(gares["lat"].min() - pad, gares["lat"].max() + pad)
        ax.set_xlabel("Longitude (°E)"); ax.set_ylabel("Latitude (°N)")
        ax.grid(True, color="#e6ebf1", lw=.6)
        ax.set_axisbelow(True)

    def points_statut(ax, taille=46, annot=None, alpha=1):
        for s in STATUTS:
            m = gares["statut"] == s
            if m.any():
                creux = s == "Abandonné"
                ax.scatter(gares.loc[m, "lon"], gares.loc[m, "lat"], s=taille, marker=MARQ[s], zorder=4, alpha=alpha,
                           facecolor="white" if creux else COUL[s], edgecolor=COUL[s] if creux else "white", linewidth=1.6 if creux else .7, label=f"{s} ({int(m.sum())})")

    # F1 — carte des statuts
    fig, ax = plt.subplots(figsize=(6.2, 8.2))
    fond_carte(ax)
    points_statut(ax)
    for _, r in gares[gares["statut"] == "En service"].iterrows():
        ax.annotate(r["nom"], (r["lon"], r["lat"]), xytext=(6, 3), textcoords="offset points", fontsize=7.5, color="#0b6b4a")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=2, frameon=False, fontsize=8.5, title="Statut des gares", title_fontsize=9)
    ax.set_title("Les 52 gares du réseau : seules 10 sont en service")
    sauver(fig, "fig_carte_statuts.png")

    # F2 — qualité des données
    champs = [(c, v) for c, v in audit["manquants_avant"].items() if v > 0]
    apres = {"etab_adresse": 0, "toilette_type": audit["manquants_apres"]["sanitaires"],
             "etab_jour": audit["manquants_apres"]["nb_jours"], "etab_creation_date": audit["manquants_apres"]["annee_creation"]}
    fig, ax = plt.subplots(figsize=(7.2, 2.9))
    y = np.arange(len(champs))
    ax.barh(y + .2, [v for _, v in champs], .38, color="#c9d3df", label=f"Avant nettoyage ({audit['n_brut']} lignes)")
    ax.barh(y - .2, [apres.get(c, 0) for c, _ in champs], .38, color="#1f5fbf", label=f"Après nettoyage ({audit['n_propre']} gares)")
    for i, (c, v) in enumerate(champs):
        ax.text(v + .6, i + .2, str(v), va="center", fontsize=8.5)
        ax.text(apres.get(c, 0) + .6, i - .2, str(apres.get(c, 0)), va="center", fontsize=8.5, color="#1f5fbf")
    ax.set_yticks(y); ax.set_yticklabels([c for c, _ in champs], family="DejaVu Sans Mono", fontsize=8.5)
    ax.invert_yaxis(); ax.set_xlabel("Valeurs manquantes"); ax.legend(frameon=False, fontsize=8.5, loc="lower right")
    ax.set_title("Valeurs manquantes par champ")
    sauver(fig, "fig_qualite.png")

    # F3 — chronologie et régions
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(9.6, 3.6), gridspec_kw={"width_ratios": [1.25, 1]})
    yrs = sorted(gares["annee_creation"].unique())
    bas = np.zeros(len(yrs))
    for s in STATUTS:
        v = np.array([((gares["annee_creation"] == a) & (gares["statut"] == s)).sum() for a in yrs])
        if v.sum():
            a1.bar([str(a) for a in yrs], v, bottom=bas, color=COUL[s], label=s, width=.62)
            bas += v
    for i, t in enumerate(bas):
        a1.text(i, t + .4, int(t), ha="center", fontsize=9, fontweight="bold")
    a1.set_title("Gares par année de mise en service"); a1.set_ylabel("Nombre de gares"); a1.legend(frameon=False, fontsize=8)
    regs = list(gares["region"].value_counts().index)
    bas = np.zeros(len(regs))
    for s in STATUTS:
        v = np.array([((gares["region"] == r) & (gares["statut"] == s)).sum() for r in regs])
        if v.sum():
            a2.barh(regs, v, left=bas, color=COUL[s], height=.55)
            bas += v
    for i, t in enumerate(bas):
        a2.text(t + .5, i, int(t), va="center", fontsize=9, fontweight="bold")
    a2.invert_yaxis(); a2.set_title("Gares par région"); a2.set_xlabel("Nombre de gares")
    fig.tight_layout()
    sauver(fig, "fig_chrono.png")

    # F4 — nombre d'ateliers : couverture et distance
    ks = list(range(1, K_MAX + 1))
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(9.6, 3.6))
    for sc, col, nom in (("A", "#1f5fbf", "A · réseau en service"), ("B", "#e08a1e", "B · réseau complet")):
        s = res["scenarios"][sc]
        a1.plot(ks, [100 * s["solutions"][k]["couverture"] for k in ks], "-o", color=col, lw=2.2, ms=5, label=nom)
        a2.plot(ks, [s["solutions"][k]["moyenne"] for k in ks], "-o", color=col, lw=2.2, ms=5, label=nom)
        kr = s["k_reco"]
        a1.plot([kr], [100 * s["solutions"][kr]["couverture"]], "o", ms=14, mfc="none", mec=col, mew=2)
        a2.plot([kr], [s["solutions"][kr]["moyenne"]], "o", ms=14, mfc="none", mec=col, mew=2)
    a1.axhline(100 * SEUIL_COUVERTURE, color="#d6336c", ls="--", lw=1)
    a1.text(K_MAX, 100 * SEUIL_COUVERTURE - 4.5, f"seuil {int(SEUIL_COUVERTURE * 100)} %", color="#d6336c", ha="right", fontsize=8.5)
    a1.set_ylim(0, 104); a1.set_xlabel("Nombre d'ateliers"); a1.set_ylabel(f"Demande à moins de {int(R)} km (%)")
    a1.set_title("Couverture"); a1.legend(frameon=False, fontsize=8.5, loc="lower right")
    a2.set_xlabel("Nombre d'ateliers"); a2.set_ylabel("Distance moyenne pondérée (km)"); a2.set_title("Distance moyenne à l'atelier")
    a2.set_ylim(bottom=0)
    for a in (a1, a2):
        a.set_xticks(ks); a.grid(True, color="#e6ebf1", lw=.6)
    fig.tight_layout()
    sauver(fig, "fig_courbes_k.png")

    # F5/F6 — plans recommandés
    def carte_plan(sc, nom):
        s = res["scenarios"][sc]
        k = s["k_reco"]
        sol = s["solutions"][k]
        fig, ax = plt.subplots(figsize=(6.4, 8.4))
        fond_carte(ax)
        for r_i, j in enumerate(sol["sites"]):
            e = Ellipse((gares.iloc[j]["lon"], gares.iloc[j]["lat"]), 2 * R / kmlon, 2 * R / kmlat,
                        fc=WC[r_i], alpha=.07, ec=WC[r_i], lw=1, ls="--", zorder=1)
            ax.add_patch(e)
        for i, g in gares.iterrows():
            j = sol["aff"][i]
            if j >= 0 and s["w"][i] > 0:
                r_i = sol["sites"].index(j)
                ax.plot([g["lon"], gares.iloc[j]["lon"]], [g["lat"], gares.iloc[j]["lat"]], color=WC[r_i], lw=.8, alpha=.75, zorder=2)
        points_statut(ax, taille=38)
        far = np.where((s["w"] > 0) & (sol["d"] > R))[0]
        if len(far):
            ax.scatter(gares.iloc[far]["lon"], gares.iloc[far]["lat"], s=190, facecolor="none", edgecolor="#d6336c", lw=1.4, ls="--", zorder=5)
        for r_i, j in enumerate(sol["sites"]):
            ax.scatter(gares.iloc[j]["lon"], gares.iloc[j]["lat"], s=520, marker="*", color=WC[r_i], edgecolor="white", lw=1.2, zorder=6)
            ax.annotate(f"{r_i + 1}", (gares.iloc[j]["lon"], gares.iloc[j]["lat"]), ha="center", va="center", fontsize=7.5, color="white", fontweight="bold", zorder=7)
            ax.annotate(gares.iloc[j]["nom"], (gares.iloc[j]["lon"], gares.iloc[j]["lat"]), xytext=(11, -3), textcoords="offset points",
                        fontsize=8.5, fontweight="bold", color=WC[r_i], zorder=7,
                        path_effects=[__import__("matplotlib.patheffects", fromlist=["x"]).withStroke(linewidth=2.4, foreground="white")])
        ax.set_title(f"Scénario {sc} · {k} ateliers · couverture {100 * sol['couverture']:.0f} % à {int(R)} km")
        h, l = ax.get_legend_handles_labels()
        h += [Line2D([0], [0], marker="*", color="w", mfc="#555", ms=15), Line2D([0], [0], marker="o", color="w", mfc="none", mec="#d6336c", ms=11, mew=1.4)]
        l += ["Atelier proposé (n° = ordre de mise en service)", f"Hors rayon de {int(R)} km"]
        ax.legend(h, l, loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=2, frameon=False, fontsize=8)
        sauver(fig, nom)
    carte_plan("A", "fig_plan_A.png")
    carte_plan("B", "fig_plan_B.png")

    # F7 — fonction de répartition des distances
    fig, ax = plt.subplots(figsize=(6.6, 3.6))
    for k, col, ls in ((3, "#8e5bd0", ":"), (B["k_reco"], "#e08a1e", "-"), (8, "#0f9d6e", "--")):
        d = np.sort(B["solutions"][k]["d"])
        ax.step(d, np.arange(1, len(d) + 1) / len(d) * 100, where="post", color=col, lw=2.2, ls=ls, label=f"B · {k} ateliers")
    d = np.sort(A["solutions"][A["k_reco"]]["d"][A["w"] > 0])
    ax.step(d, np.arange(1, len(d) + 1) / len(d) * 100, where="post", color="#1f5fbf", lw=2.2, label=f"A · {A['k_reco']} ateliers (gares en service)")
    ax.axvline(R, color="#d6336c", ls="--", lw=1); ax.text(R + 1, 8, f"rayon {int(R)} km", color="#d6336c", fontsize=8.5)
    ax.set_xlabel("Distance à l'atelier le plus proche (km)"); ax.set_ylabel("Part des gares (%)")
    ax.set_title("Distribution des distances gares → ateliers"); ax.legend(frameon=False, fontsize=8.5, loc="lower right")
    ax.grid(True, color="#e6ebf1", lw=.6)
    sauver(fig, "fig_distances.png")

    # F8 — sensibilité au rayon
    sens = res["sensibilite"]["rayons"]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(9.6, 3.6), gridspec_kw={"width_ratios": [1.3, 1]})
    cm = plt.get_cmap("viridis")
    for n, rr in enumerate(sens["valeurs"]):
        a1.plot(ks, [100 * sens["tab"]["B"][rr][k] for k in ks], "-o", ms=4, lw=2, color=cm(n / (len(sens["valeurs"]) - 1) * .9), label=f"{rr} km")
    a1.axhline(100 * SEUIL_COUVERTURE, color="#d6336c", ls="--", lw=1)
    a1.set_xlabel("Nombre d'ateliers"); a1.set_ylabel("Demande couverte (%)"); a1.set_title("Scénario B : couverture selon le rayon")
    a1.legend(frameon=False, fontsize=8, ncol=2, title="rayon", title_fontsize=8.5, loc="lower right"); a1.set_xticks(ks)
    a1.grid(True, color="#e6ebf1", lw=.6)
    larg = .38
    xs = np.arange(len(sens["valeurs"]))
    for off, sc, col in ((-larg / 2, "A", "#1f5fbf"), (larg / 2, "B", "#e08a1e")):
        v = [sens["k_min"][sc][rr] or K_MAX + 1 for rr in sens["valeurs"]]
        b = a2.bar(xs + off, v, larg, color=col, label=f"Scénario {sc}")
        for xx, vv in zip(xs + off, v):
            a2.text(xx, vv + .15, f"{vv}" if vv <= K_MAX else f">{K_MAX}", ha="center", fontsize=8.5)
    a2.set_xticks(xs); a2.set_xticklabels([str(r) for r in sens["valeurs"]])
    a2.set_xlabel("Rayon d'intervention (km)"); a2.set_ylabel(f"Ateliers pour ≥ {int(SEUIL_COUVERTURE * 100)} %")
    a2.set_title("Ateliers nécessaires"); a2.legend(frameon=False, fontsize=8.5)
    fig.tight_layout()
    sauver(fig, "fig_sensibilite.png")

    # F9 — priorités
    pr = gares.assign(p=res["priorite"]).sort_values("p", ascending=False).head(15)
    fig, ax = plt.subplots(figsize=(6.6, 4.6))
    ax.barh(pr["nom"], pr["p"], color=[COUL[s] for s in pr["statut"]], height=.7)
    for i, (p, s) in enumerate(zip(pr["p"], pr["statut"])):
        ax.text(p + .6, i, f"{p:.0f}", va="center", fontsize=8.5)
    ax.invert_yaxis(); ax.set_xlim(0, 100); ax.set_xlabel("Indice de priorité d'intervention (0-100)")
    ax.set_title("15 gares les plus prioritaires")
    ax.legend([plt.Rectangle((0, 0), 1, 1, color=COUL[s]) for s in STATUTS if s in set(pr["statut"])],
              [s for s in STATUTS if s in set(pr["statut"])], frameon=False, fontsize=8.5, loc="lower right")
    sauver(fig, "fig_priorite.png")
    return sorties
