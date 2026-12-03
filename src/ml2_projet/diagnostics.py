"""Tableaux et figures des notebooks calculés à partir des prédictions hors pli."""

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from IPython.display import Markdown, display
from matplotlib.ticker import PercentFormatter
from sklearn.metrics import precision_recall_curve


def nombre(valeur, decimales=2):
    """Nombre au format français pour les annotations et les commentaires."""
    return f"{valeur:.{decimales}f}".replace(".", ",")


def tableau_scores(classement):
    colonnes = {
        "variables": "Variables", "transformation": "Transformation",
        "ap_moyenne": "AP moyenne", "ap_ecart_type": "Écart-type AP",
        "ap_oof": "AP hors pli", "roc_auc": "ROC-AUC hors pli",
    }
    return classement.set_index("nom")[list(colonnes)].rename(columns=colonnes).rename_axis("Modèle").round(4)


def tableau_decisions(classement):
    tableau = classement.set_index("nom").copy()
    tableau["alertes"] = tableau["tp"] + tableau["fp"]
    tableau["taux_fp"] = tableau["fp"] / (tableau["fp"] + tableau["tn"])
    pourcentages = ["precision", "rappel", "taux_fp"]
    tableau[pourcentages] = (100 * tableau[pourcentages]).round(2)
    colonnes = {
        "seuil_reference": "Seuil", "precision": "Précision (%)", "rappel": "Rappel (%)",
        "f1": "F1", "alertes": "Alertes", "tp": "TP", "fn": "FN", "fp": "FP", "tn": "TN",
        "taux_fp": "Taux FP (%)",
    }
    return tableau[list(colonnes)].rename(columns=colonnes).rename_axis("Modèle").round(4)


def tracer_matrice(ax, mesures):
    """Effectifs annotés et couleur normalisée dans chaque classe réelle."""
    effectifs = np.array([[mesures["tn"], mesures["fp"]], [mesures["fn"], mesures["tp"]]], dtype=int)
    totaux = effectifs.sum(axis=1, keepdims=True)
    parts = np.divide(effectifs, totaux, out=np.zeros((2, 2)), where=totaux > 0)
    ax.imshow(parts, cmap="Blues", vmin=0, vmax=1, interpolation="nearest")
    for (i, j), n in np.ndenumerate(effectifs):
        relatif = nombre(100 * parts[i, j], 1) + " %" if totaux[i, 0] else "—"
        couleur = "white" if parts[i, j] > 0.62 else "#132b45"
        ax.text(j, i - 0.09, f"{n:,}".replace(",", " "), color=couleur, fontsize=14,
                fontweight="bold", ha="center", va="center")
        ax.text(j, i + 0.16, relatif, color=couleur, fontsize=9, ha="center", va="center")
    ax.set_xticks([0, 1], labels=["Autre", "Candidate"])
    ax.set_yticks([0, 1], labels=["Autre", "Candidate"])
    ax.set(xlabel="Décision du modèle", ylabel="Classe du catalogue")
    ax.tick_params(length=0, pad=5)


def figure_modele(y, scores, resultat):
    """Matrice au seuil de référence et courbe PR sur les mêmes planètes."""
    mesures = resultat["oof"]
    seuil = nombre(resultat["seuil_reference"])
    fig, (matrice, courbe) = plt.subplots(
        1, 2, figsize=(9.0, 4.0), width_ratios=(1, 1.55), layout="constrained",
    )
    fig.suptitle(resultat["nom"], fontsize=14, fontweight="bold")
    tracer_matrice(matrice, mesures)
    matrice.set_title(f"Matrice au seuil de {seuil}", fontsize=11)

    precision, rappel, _ = precision_recall_curve(y, scores)
    courbe.step(rappel, precision, where="post", color="#006b76", linewidth=1.8)
    prevalence = float(np.mean(y))
    courbe.axhline(prevalence, linestyle="--", linewidth=1, color="#586270",
                   label=f"Prévalence {nombre(100 * prevalence, 1)} %")
    # La précision d'une alerte est indéfinie lorsque le modèle n'en émet aucune.
    if mesures["tp"] + mesures["fp"] > 0:
        courbe.scatter(mesures["rappel"], mesures["precision"], marker="D", s=56,
                       color="#b34218", edgecolors="white", linewidths=0.9, zorder=4,
                       label=f"Seuil {seuil}")
    courbe.set(xlabel="Rappel", ylabel="Précision", xlim=(-0.025, 1.025), ylim=(-0.02, 1.045))
    courbe.set_title("Courbe précision–rappel hors pli", fontsize=11)
    courbe.set_xticks(np.linspace(0, 1, 5))
    courbe.set_yticks(np.linspace(0, 1, 5))
    courbe.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    courbe.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    courbe.grid(alpha=0.16)
    courbe.legend(loc="upper center", bbox_to_anchor=(0.5, -0.21), ncol=2, frameon=False, fontsize=9)
    return fig


def figure_ap_par_pli(etude, classement, details):
    """AP par modèle et pli, dans l'ordre du classement de la famille."""
    plis = np.unique(etude.plis)
    valeurs = pd.DataFrame(
        {cle: {p["pli"]: p["ap"] for p in details[cle]["plis"]} for cle in classement["id"]}
    ).T.loc[:, plis].to_numpy()
    fig, ax = plt.subplots(figsize=(max(8.0, len(plis) + 3.2), max(3.2, 0.46 * len(classement) + 1.4)),
                           layout="constrained")
    couleurs = ax.imshow(valeurs, cmap="Blues", vmin=0, vmax=1, aspect="auto", interpolation="nearest")
    for (i, j), ap in np.ndenumerate(valeurs):
        ax.text(j, i, nombre(ap, 3), ha="center", va="center", fontsize=9,
                color="white" if ap > 0.62 else "#132b45")
    effectifs = [int(etude.y[etude.plis == k].sum()) for k in plis]
    ax.set_xticks(range(len(plis)), labels=[f"Pli {k}\n{n} cand." for k, n in zip(plis, effectifs)])
    ax.set_yticks(range(len(classement)), labels=classement["nom"])
    ax.tick_params(length=0, pad=5)
    ax.set_title("Average Precision sur les étoiles de chaque pli")
    fig.colorbar(couleurs, ax=ax, label="AP", shrink=0.85)
    return fig


def afficher_figure(figure, chemin):
    chemin.parent.mkdir(parents=True, exist_ok=True)
    try:
        figure.savefig(chemin, dpi=145, bbox_inches="tight")
        display(figure)
    finally:
        plt.close(figure)


def afficher_stabilite(etude, classement, details):
    premier = details[classement.iloc[0]["id"]]
    dossier = etude.dossier / "figures" / premier["famille"]
    afficher_figure(figure_ap_par_pli(etude, classement, details), dossier / "ap_par_pli.png")
    bas = min(premier["plis"], key=lambda p: p["ap"])
    haut = max(premier["plis"], key=lambda p: p["ap"])
    display(Markdown(
        f"Pour **{premier['nom']}**, premier de cette famille en AP moyenne, l’AP varie de "
        f"**{nombre(bas['ap'], 3)}** (pli {bas['pli']}, {bas['tp'] + bas['fn']} candidates) à "
        f"**{nombre(haut['ap'], 3)}** (pli {haut['pli']}, {haut['tp'] + haut['fn']} candidates)."
    ))


def afficher_diagnostics(etude, classement, details, oof):
    for identifiant in classement["id"]:
        resultat = details[identifiant]
        m = resultat["oof"]
        candidates, alertes = m["tp"] + m["fn"], m["tp"] + m["fp"]
        if alertes:
            lecture = (
                f"**{m['tp']} candidates retrouvées sur {candidates}** au seuil de "
                f"{nombre(resultat['seuil_reference'])}. Le modèle signale **{alertes}** planètes, "
                f"dont **{m['fp']}** hors sélection du catalogue. "
                f"Sa précision atteint {nombre(100 * m['precision'], 1)} % et son F1 {nombre(m['f1'], 3)}."
            )
        else:
            lecture = (
                f"Le modèle émet **zéro alerte** au seuil de {nombre(resultat['seuil_reference'])}. "
                f"Les **{candidates} candidates** sont toutes manquées. La précision au seuil est "
                "indéfinie et le tableau indique zéro par convention."
            )
        display(Markdown(f"#### {resultat['nom']}\n\n{lecture}"))
        figure = figure_modele(etude.y, oof[identifiant], resultat)
        dossier = etude.dossier / "figures" / resultat["famille"]
        afficher_figure(figure, dossier / f"{identifiant}.png")
