"""Fabrique le lien, le widget et le QR code d'un office (voir README : « Agenda géolocalisé d'un office »).

Usage :
  python scripts/lien_office.py "Office de tourisme de Jonzac" Jonzac --base https://g-impact.autonomus.fr/app/
  (--dist tout|5|10|20|30|pied ; l'adresse --base est mémorisée dans outils/base.txt)
Résultat dans outils/offices/<nom>/ : lien.txt, widget.html, qr.svg, qr.png. Nécessite : pip install segno
"""
import argparse, json, os, re, sys, unicodedata, urllib.parse
import segno

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE_FICHIER = os.path.join(RACINE, "outils", "base.txt")


def norm(s):
    return unicodedata.normalize("NFD", s).encode("ascii", "ignore").decode().lower().strip()


def main():
    a = argparse.ArgumentParser()
    a.add_argument("office")
    a.add_argument("commune")
    a.add_argument("--dist", default="tout", choices=["tout", "5", "10", "20", "30", "pied"])
    a.add_argument("--base")
    a.add_argument("--dep", help="numéro du département si le nom existe en plusieurs exemplaires")
    a = a.parse_args()
    base = a.base or (open(BASE_FICHIER, encoding="utf-8").read().strip() if os.path.exists(BASE_FICHIER) else None)
    if not base:
        sys.exit("Donnez l'adresse de l'app avec --base https://g-impact.autonomus.fr/app/")
    if not base.endswith("/"):
        base += "/"
    open(BASE_FICHIER, "w", encoding="utf-8").write(base)
    communes = json.load(open(os.path.join(RACINE, "data", "communes.json"), encoding="utf-8"))
    cand = [c for c in communes if norm(c[0]) == norm(a.commune) and (not a.dep or c[3] == a.dep)]
    if len(cand) > 1:
        sys.exit("Plusieurs communes portent ce nom : " + ", ".join(f"{c[0]} ({c[3]})" for c in cand) + ". Ajoutez --dep NUMERO.")
    trouvee = cand[0][0] if cand else None
    dep = cand[0][3] if cand else None
    if not trouvee:
        proches = [c[0] for c in communes if norm(a.commune)[:4] in norm(c[0])][:8]
        sys.exit(f"Commune « {a.commune} » introuvable. Proches : {', '.join(proches) or 'aucune'}")
    q = {"c": trouvee, "dep": dep, "d": a.dist, "o": a.office}
    lien = base + "?" + urllib.parse.urlencode(q)
    emb = base + "?" + urllib.parse.urlencode(dict(q, emb="1"))
    dossier = os.path.join(RACINE, "outils", "offices", re.sub(r"[^a-z0-9]+", "-", norm(a.office)).strip("-"))
    os.makedirs(dossier, exist_ok=True)
    open(os.path.join(dossier, "lien.txt"), "w", encoding="utf-8").write(lien + "\n")
    open(os.path.join(dossier, "widget.html"), "w", encoding="utf-8").write(
        f'<iframe src="{emb}" width="100%" height="640" style="border:0;max-width:480px" title="Sorties autour de chez vous" loading="lazy" allow="geolocation"></iframe>\n')
    qr = segno.make(lien, error="m")
    qr.save(os.path.join(dossier, "qr.svg"), scale=10, border=4)
    qr.save(os.path.join(dossier, "qr.png"), scale=12, border=4)
    print("Lien :", lien)
    print("Dossier :", dossier)


if __name__ == "__main__":
    main()
