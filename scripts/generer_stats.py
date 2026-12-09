"""Genere les cartes de statistiques du profil (stats/*.svg).

Lance chaque jour par .github/workflows/stats.yml avec le GITHUB_TOKEN de l'action.
Aucune dependance externe : uniquement la bibliotheque standard.
"""
from __future__ import annotations

import json
import os
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

UTILISATEUR = os.getenv("GITHUB_USER", "Adr43n")
API = "https://api.github.com"
JETON = os.getenv("GITHUB_TOKEN", "")
SORTIE = Path(__file__).resolve().parents[1] / "stats"

# Langages de mise en forme ignores ; les notebooks comptent comme du Python
IGNORES = {"HTML", "CSS", "SCSS", "Shell", "Batchfile", "Makefile", "Dockerfile", "Procfile"}
ALIAS = {"Jupyter Notebook": "Python"}
SEUIL = 0.10  # un langage compte pour un projet s'il represente au moins 10 % de son code

COULEURS = {
    "Python": "#3572A5", "Java": "#B07219", "PHP": "#4F5D95", "JavaScript": "#F1E05A",
    "TypeScript": "#3178C6", "C": "#555555", "SQL": "#E38C00", "PLSQL": "#DAD8D8",
    "Ada": "#02F88C", "Vue": "#41B883",
}
FOND, CARTE, BLEU, TEXTE, GRIS = "#0F1A2B", "#18273E", "#5B9BD5", "#F0F4F8", "#96A8BE"


def appel(url: str, donnees: dict | None = None):
    requete = urllib.request.Request(url, data=json.dumps(donnees).encode() if donnees else None)
    requete.add_header("Accept", "application/vnd.github+json")
    requete.add_header("User-Agent", "stats-profil")
    if donnees:
        requete.add_header("Content-Type", "application/json")
    if JETON:
        requete.add_header("Authorization", f"Bearer {JETON}")
    with urllib.request.urlopen(requete, timeout=30) as reponse:
        return json.load(reponse)


def collecter() -> dict:
    depots = [d for d in appel(f"{API}/users/{UTILISATEUR}/repos?per_page=100&type=owner")
              if not d["fork"] and not d["private"] and d["name"].lower() != UTILISATEUR.lower()]
    projets_par_langage: dict[str, int] = {}
    octets_par_langage: dict[str, int] = {}
    for depot in depots:
        langues = appel(depot["languages_url"])
        utiles: dict[str, int] = {}
        for nom, octets in langues.items():
            nom = ALIAS.get(nom, nom)
            if nom not in IGNORES:
                utiles[nom] = utiles.get(nom, 0) + octets
        total = sum(utiles.values())
        for nom, octets in utiles.items():
            octets_par_langage[nom] = octets_par_langage.get(nom, 0) + octets
            if total and octets / total >= SEUIL:
                projets_par_langage[nom] = projets_par_langage.get(nom, 0) + 1

    contributions = None
    try:
        requete = {"query": "query($l:String!){user(login:$l){contributionsCollection{"
                            "contributionCalendar{totalContributions}}}}",
                   "variables": {"l": UTILISATEUR}}
        resultat = appel(f"{API}/graphql", requete)
        contributions = resultat["data"]["user"]["contributionsCollection"]["contributionCalendar"]["totalContributions"]
    except Exception:
        pass

    profil = appel(f"{API}/users/{UTILISATEUR}")
    return {
        "projets": len(depots),
        "langages": projets_par_langage,
        "octets": octets_par_langage,
        "contributions": contributions,
        "depuis": profil["created_at"][:4],
    }


def esc(texte: str) -> str:
    return texte.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def carte_langages(langages: dict[str, int], octets: dict[str, int], hauteur: int) -> str:
    tri = sorted(langages.items(), key=lambda x: (-x[1], -octets.get(x[0], 0)))[:6]
    maxi = max((n for _, n in tri), default=1)
    lignes = []
    for i, (nom, n) in enumerate(tri):
        y = 78 + i * 26
        largeur = 190 * n / maxi
        couleur = COULEURS.get(nom, BLEU)
        lignes.append(
            f'<text x="24" y="{y + 11}" class="t">{esc(nom)}</text>'
            f'<rect x="128" y="{y}" width="190" height="14" rx="7" fill="#22344F"/>'
            f'<rect x="128" y="{y}" width="{largeur:.1f}" height="14" rx="7" fill="{couleur}"/>'
            f'<text x="330" y="{y + 11}" class="n">{n} projet{"s" if n > 1 else ""}</text>'
        )
    return entete(hauteur, "Langages de mes projets publics") + "".join(lignes) + "</svg>"


def elements_chiffres(d: dict) -> list[tuple[str, str]]:
    items = [("Projets publics", str(d["projets"])), ("Langages", str(len(d["langages"])))]
    if d.get("contributions") is not None:
        items.insert(1, ("Contributions sur 12 mois", str(d["contributions"])))
    items.append(("Sur GitHub depuis", d["depuis"]))
    return items


def carte_chiffres(d: dict, hauteur: int) -> str:
    items = elements_chiffres(d)
    corps = []
    for i, (label, valeur) in enumerate(items):
        y = 84 + i * 30
        corps.append(f'<text x="24" y="{y}" class="t">{esc(label)}</text>'
                     f'<text x="396" y="{y}" class="v" text-anchor="end">{esc(valeur)}</text>')
    return entete(hauteur, "En chiffres") + "".join(corps) + "</svg>"


def entete(hauteur: int, titre: str) -> str:
    maj = datetime.now(timezone.utc).strftime("%d/%m/%Y")
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="420" height="{hauteur}" viewBox="0 0 420 {hauteur}">'
        "<style>"
        f".h{{font:700 17px 'Segoe UI',Helvetica,Arial,sans-serif;fill:{TEXTE}}}"
        f".t{{font:500 13px 'Segoe UI',Helvetica,Arial,sans-serif;fill:{TEXTE}}}"
        f".n{{font:400 12px 'Segoe UI',Helvetica,Arial,sans-serif;fill:{GRIS}}}"
        f".v{{font:700 16px 'Segoe UI',Helvetica,Arial,sans-serif;fill:{BLEU}}}"
        f".m{{font:400 10px 'Segoe UI',Helvetica,Arial,sans-serif;fill:{GRIS}}}"
        "</style>"
        f'<rect width="420" height="{hauteur}" rx="12" fill="{CARTE}" stroke="#2A3F5F"/>'
        f'<rect x="24" y="22" width="4" height="22" rx="2" fill="{BLEU}"/>'
        f'<text x="36" y="39" class="h">{esc(titre)}</text>'
        f'<text x="396" y="39" class="m" text-anchor="end">maj {maj}</text>'
    )


def ecrire(d: dict) -> None:
    SORTIE.mkdir(exist_ok=True)
    # meme hauteur pour les deux cartes, pour qu'elles s'alignent cote a cote
    h_langages = 78 + min(len(d["langages"]), 6) * 26 + 10
    h_chiffres = 84 + (len(elements_chiffres(d)) - 1) * 30 + 24
    hauteur = max(h_langages, h_chiffres)
    (SORTIE / "langages.svg").write_text(carte_langages(d["langages"], d.get("octets", {}), hauteur), encoding="utf-8")
    (SORTIE / "chiffres.svg").write_text(carte_chiffres(d, hauteur), encoding="utf-8")


if __name__ == "__main__":
    donnees = collecter()
    print(json.dumps(donnees, ensure_ascii=False, indent=2))
    ecrire(donnees)
