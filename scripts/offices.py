#!/usr/bin/env python3
"""Récupère les sorties des offices de tourisme (Charente-Maritime pour l'instant) et écrit data/offices.json, au format de l'app Ğ-impact Sorties.
Sources : OpenAgenda (agrège plusieurs agendas) + offices de tourisme (un connecteur par plateforme).
Lancer : PYTHONUTF8=1 python scripts/offices.py
Ajouter un office : écrire une fonction qui renvoie des dicts « brut » (voir source_wpetourisme) et l'ajouter à SOURCES."""
import json, re, sys, urllib.parse, urllib.request, datetime as dt, os, html
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PARIS = ZoneInfo("Europe/Paris")
HORIZON_DAYS = 90
UA = {"User-Agent": "Mozilla/5.0 (G-impact app prototype)"}

# Critères éditoriaux G-impact : pas de loto, bal, karaoké, DJ, match, fête foraine
EXCLUS = re.compile(r"\b(loto|quine|bal\b|bal populaire|karaok|d\.?j\b|dj set|match|fête foraine|fete foraine|brocante|vide[- ]grenier|vide[- ]dressing|tournoi de (foot|rugby|basket)|pronostic|thé dansant|the dansant|repas dansant|tombola|cérémonie|ceremonie|annulé|annule)", re.I)
MARCHE_HEBDO = re.compile(r"^(le |la |les )?(p'?tit )?march[ée]s?\b(?!.*(noël|noel|nocturne|gourmand|producteurs|artisan|créateur|createur|art\b))", re.I)  # marchés de tous les jours : pas des sorties
HORS_SUJET = re.compile(r"(collecte de sang|don du sang|réunion publique|reunion publique|conseil municipal|permanence|assemblée générale|mercredis de l'intérim|recrute|recrutement|pour les professionnels|réservé aux professionnels|france travail|pôle emploi|portage salarial|job dating|salon de l'emploi|webinaire)", re.I)

GENRES = [  # l'ordre compte : le premier qui correspond gagne (« festival » est traité à part, sur le titre seulement)
    ("marche", "Marchés", r"(\bmarché|\bmarche de|\bfoire\b|producteurs locaux)"),
    ("concert", "Concerts", r"(concert|musique|musical|jazz|\brock\b|chorale|\bchant|orchestre|opéra|opera|récital|recital|\blive\b|fanfare|\brap\b|électro|electro|blues|\bsoul\b|gospel)"),
    ("cine", "Ciné & débats", r"(cinéma|cinema|\bfilm|projection|documentaire|\bciné\b|court-métrage|débat|debat|conférence|conference|café philo|cafe philo|rencontre avec)"),
    ("lecture", "Lectures", r"(lecture|lecteur|\blivre|bibliothèque|bibliotheque|médiathèque|mediatheque|dédicace|dedicace|poésie|poesie|écriture|ecriture|heure du conte|\bconte\b|\bcontes\b|littéraire|litteraire)"),
    ("expo", "Musées & expos", r"(exposition|\bexpo\b|vernissage|musée|musee|galerie|patrimoine|photograph|peinture|art contemporain|sculpture)"),
    ("atelier", "Ateliers & stages", r"(atelier|\bstage|initiation|formation|\bcours\b|créatif|creatif|bricolage|fabriquez)"),
    ("sport", "Sport", r"(course à pied|course a pied|running|marathon|foulées|foulees|corrida|\bcross\b|jogging|swimrun|\brun\b|\btrail|yoga|\bvélo|\bvelo|cyclo|natation|\bvoile\b|surf|escalade|\bsport|\bgym|pilates|kayak|paddle|pétanque|petanque|tennis|\bfoot|rugby|basket|marche nordique|sophrologie|bien-être|bain de|plongée|plongee)"),
    ("balade", "Balades & visites", r"(balade|randonn|\brando\b|promenade|\bvisite|circuit|parcours|découverte|decouverte|sortie guidée|escapade)"),
    ("nature", "Nature", r"(\bnature|jardin|oiseaux|ornitho|marais|\bplage|\bdune|forêt|foret|botani|écologi|ecologi|permaculture|potager|biodiversité|biodiversite|\bphare|réserve naturelle|littoral|marée|maree)"),
    ("evenement", "Événements", r"(noël|noel|réveillon|reveillon|illuminations|\bfête|\bfete\b|\bfeerie|féerie|feu d'artifice|village de|animation|inauguration|\bsalon\b|journée|journee|carnaval|défilé|defile)"),
]
GENRE_LABELS = {g[0]: g[1] for g in GENRES}
GENRE_LABELS["festival"] = "Festivals"
GENRE_LABELS["sortie"] = "Sorties"
# ordre d'affichage voulu par Annka
GENRE_LABELS = {k: GENRE_LABELS[k] for k in ["balade", "atelier", "concert", "expo", "cine", "lecture", "marche", "festival", "evenement", "sortie", "sport", "nature"]}
MOIS = {m: i + 1 for i, m in enumerate("janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split())}


def classer(titre, reste):
    if re.search(r"festival", titre, re.I):
        return "festival"
    if re.match(r"\s*(atelier|stage)", titre, re.I):
        return "atelier"
    for source in (titre, f"{titre} {reste}"):
        for gid, _, rx in GENRES:
            if re.search(rx, source, re.I):
                return gid
    return "sortie"


def http(url, body=None):
    data = json.dumps(body).encode() if body is not None else None
    h = dict(UA)
    if body is not None:
        h["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=h)
    with urllib.request.urlopen(req, timeout=90) as r:
        return json.load(r)


def propre(t):
    t = html.unescape(t or "")
    t = t.replace("$undefined", "")  # valeur vide des données Next.js (La Rochelle)
    t = re.sub(r"<[^>]+>", " ", t)
    t = re.sub(r"https?://\S+", "", t)
    t = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "", t)                  # e-mails retirés
    t = re.sub(r"(?<!\d)(?:\+33|0)[1-9](?:[ .]?\d{2}){4}", "", t)    # téléphones retirés
    return re.sub(r"\s+", " ", t).strip()


# ---------- Source 1 : OpenAgenda ----------
OA = "https://public.opendatasoft.com/api/explore/v2.1/catalog/datasets/evenements-publics-openagenda/records"


def source_openagenda(now, limite):
    where = 'location_department="Charente-Maritime" AND lastdate_end>=now()'
    recs, offset = [], 0
    while True:
        qs = urllib.parse.urlencode({"limit": 100, "offset": offset, "where": where, "order_by": "firstdate_begin"})
        d = http(f"{OA}?{qs}")
        recs += d.get("results", [])
        if len(recs) >= d.get("total_count", 0) or not d.get("results"):
            break
        offset += 100
    out = []
    for r in recs:
        c = r.get("location_coordinates")
        if not c:
            continue
        try:
            tims = json.loads(r.get("timings") or "[]")
        except Exception:
            tims = []
        dates = []
        for t in tims:
            try:
                b, e = dt.datetime.fromisoformat(t["begin"]), dt.datetime.fromisoformat(t["end"])
            except Exception:
                continue
            if e >= now and b <= limite:
                dates.append((b, e, True))
        out.append({
            "cle": "oa" + str(r["uid"]), "titre": propre(r.get("title_fr")), "court": propre(r.get("description_fr")),
            "long": propre(r.get("longdescription_fr")), "mots": "", "dates": dates[:8],
            "lieu": r.get("location_name") or "", "adresse": r.get("location_address") or "", "commune": r.get("location_city") or "",
            "lat": c["lat"], "lng": c["lon"], "tarif": propre(r.get("conditions_fr"))[:120],
            "image": r.get("thumbnail") or r.get("image") or "", "lien": r.get("canonicalurl") or "",
            "site_lieu": r.get("location_website") or "", "tel_lieu": r.get("location_phone") or "", "source": "OpenAgenda",
            "lieu_id": "oa" + str(r.get("location_uid") or ""), "lieu_texte": propre(r.get("location_description_fr"))[:300],
        })
    return out


# ---------- Source 2 : offices de tourisme sous le plugin « wp-etourisme » (ex. Royan Atlantique) ----------
def source_wpetourisme(base, id_page, nom, now, limite):
    api = f"{base}/wp-json/wp-etourisme/query/search"
    cartes, geos, paged = [], {}, 1
    while paged <= 40:
        p = http(api, {"langCode": "fr", "idPage": id_page, "paged": paged})
        parts = re.split(r'(?=<li class="wpet-block-list__offer")', p["templates"]["offers"])[1:]
        if not parts:
            break
        data = json.loads(p["data"]) if isinstance(p["data"], str) else p["data"]
        for d in data:
            g = (d.get("wpetFields") or {}).get("geo") or {}
            if g.get("coordinates"):
                geos[str(d["ID"])] = g["coordinates"]
        cartes += parts
        if len(cartes) >= int(p.get("results", 0)):
            break
        paged += 1
    groupes = {}
    for c in cartes:
        m = re.search(r'data-wpet-offer="(\d+)"', c)
        pid = m.group(1) if m else None
        oid = (re.search(r'data-layer-wpet-offer-id="(\d+)"', c) or [None, pid])[1]
        per = re.search(r'iris-card__period__day"[^>]*>\s*(\d+)\s*<.*?monthName"[^>]*>\s*([^<\s]+)\s*<.*?__year"[^>]*>\s*(\d{4})', c, re.S)
        if not (pid and per and pid in geos):
            continue
        jour, mois, an = int(per.group(1)), MOIS.get(per.group(2).lower()), int(per.group(3))
        if not mois:
            continue
        texte = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c))
        hm = re.search(r"\b(\d{1,2}) ?h ?(\d{2})?\b", texte)
        h, mi = (int(hm.group(1)), int(hm.group(2) or 0)) if hm else (0, 0)
        b = dt.datetime(an, mois, jour, h, mi, tzinfo=PARIS)
        e = b + dt.timedelta(hours=2 if hm else 24)
        if e < now or b > limite:
            continue
        titre = html.unescape((re.search(r'data-layer-wpet-offer-title="([^"]*)"', c) or [None, ""])[1])
        lien = (re.search(r'<a class="stretched-link[^>]*href="([^"]+)"', c) or [None, ""])[1]
        g = groupes.setdefault(oid, {
            "cle": f"{nom}{oid}", "titre": propre(titre), "court": "", "long": "", "mots": propre((re.search(r'data-layer-wpet-offer-flux="([^"]*)"', c) or [None, ""])[1]),
            "dates": [], "lieu": "", "adresse": "", "commune": html.unescape((re.search(r'data-layer-wpet-offer-location="([^"]*)"', c) or [None, ""])[1]),
            "lat": geos[pid][1], "lng": geos[pid][0],
            "tarif": propre(" ".join(re.findall(r"<strong>(.*?)</strong>", c, re.S)[:1])),
            "image": (re.search(r'<img[^>]+src="([^"]+)"', c) or [None, ""])[1], "lien": lien,
            "site_lieu": "", "tel_lieu": "", "source": f"Office de tourisme {nom}", "lieu_id": "", "lieu_texte": "",
        })
        g["dates"].append((b, e, bool(hm)))
    return list(groupes.values())


# ---------- Source 3 : Office de tourisme de La Rochelle (nous-larochelle.fr, site Next.js) ----------
LR = "https://www.nous-larochelle.fr"
JOURS = ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"]


def get_html(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8", "replace")


def next_data(page):
    """Recompose les données JSON embarquées par Next.js (self.__next_f.push)."""
    out = []
    for c in re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)</script>', page, re.S):
        try:
            out.append(json.loads('"' + c + '"'))
        except Exception:
            pass
    return "".join(out)


def occurrences_lr(u, now, limite):
    i = u.find('"periodesOuvertures":')
    if i < 0:
        return []
    j = u.index("[", i)
    dep = 0
    for k in range(j, len(u)):
        dep += (u[k] == "[") - (u[k] == "]")
        if dep == 0:
            break
    try:
        periodes = json.loads(u[j:k + 1])
    except Exception:
        return []
    res = []
    today = now.astimezone(PARIS).date()
    fin_max = limite.astimezone(PARIS).date()
    for p in periodes:
        try:
            d0 = dt.date.fromisoformat(p["dateDebut"]); d1 = dt.date.fromisoformat(p["dateFin"])
        except Exception:
            continue
        d0 = max(d0, today); d1 = min(d1, fin_max)
        tps = [tp for h in p.get("horaires", []) for tp in h.get("timePeriods", []) if not tp.get("closed")]
        d = d0
        while d <= d1 and len(res) < 12:
            cren = [tp for tp in tps if not tp.get("weekdays") or JOURS[d.weekday()] in tp["weekdays"]]
            if tps and not cren:
                d += dt.timedelta(days=1); continue
            fr = next((f for tp in cren for f in tp.get("timeFrames", []) if f.get("startTime")), None)
            if fr:
                hh, mm = map(int, fr["startTime"].split(":")[:2])
                b = dt.datetime(d.year, d.month, d.day, hh, mm, tzinfo=PARIS)
                fe = fr.get("endTime")
                e = dt.datetime(d.year, d.month, d.day, int(fe[:2]), int(fe[3:5]), tzinfo=PARIS) if fe else b + dt.timedelta(hours=2)
                if e <= b:
                    e = b + dt.timedelta(hours=2)
                res.append((b, e, True))
            else:
                b = dt.datetime(d.year, d.month, d.day, 0, 0, tzinfo=PARIS)
                res.append((b, b + dt.timedelta(hours=24), False))
            d += dt.timedelta(days=1)
    return [r for r in res if r[1] >= now][:8]


def fiche_lr(path, now, limite):
    page = get_html(LR + path)
    u = next_data(page)
    titre = propre((re.search(r"<h1[^>]*>(.*?)</h1>", page, re.S) or [None, ""])[1])
    m = re.search(r'"variant":"service".{0,200}?"coordinates":\[(-?[\d.]+),(-?[\d.]+)\]', u, re.S)
    if not titre or not m:
        return None
    dates = occurrences_lr(u, now, limite)
    desc = (re.search(r'"description":"((?:[^"\\]|\\.)*)","detailedDescription"', u) or [None, ""])[1]
    det = (re.search(r'"detailedDescription":"((?:[^"\\]|\\.)*)"', u) or [None, ""])[1]
    ad = re.search(r'"sitAddress":\{"placeName":"((?:[^"\\]|\\.)*)","address":"((?:[^"\\]|\\.)*)"', u)
    site = (re.search(r'"link":"([^"]+)","type":"website"', u) or [None, ""])[1]
    img = (re.search(r'<meta property="og:image" content="([^"]+)"', page) or [None, ""])[1]
    adresse = ad.group(2) if ad else ""
    commune = (re.search(r"\b\d{5}\s+([A-ZÉÈÀ][^,;\n]+)$", adresse.strip()) or [None, ""])[1].strip()
    if not commune:
        commune = "La Rochelle"
    cat = (re.search(r"/information-touristique/([^/]+)/", path) or [None, ""])[1]
    return {
        "cle": "lr" + path.rsplit("/", 1)[-1], "titre": titre, "court": propre(desc), "long": propre(det), "mots": cat.replace("-", " "),
        "dates": dates, "lieu": propre(ad.group(1)) if ad else "", "adresse": propre(adresse), "commune": commune,
        "lat": float(m.group(1)), "lng": float(m.group(2)), "tarif": "", "image": img, "lien": LR + path,
        "site_lieu": "", "tel_lieu": "", "source": "Office de tourisme de La Rochelle", "lieu_id": ("lr" + re.sub(r"\W+", "", (ad.group(1) + commune).lower())) if ad and ad.group(1) else "", "lieu_texte": "",
    }


def source_larochelle(now, limite):
    d0 = now.astimezone(PARIS).date().isoformat(); d1 = limite.astimezone(PARIS).date().isoformat()
    chemins, page = [], 1
    while page <= 40:
        h = get_html(f"{LR}/fr/pratique/agenda/agenda-complet?from={d0}&to={d1}&page={page}")
        liens = [x for x in dict.fromkeys(re.findall(r'href="(/fr/information-touristique/[^"#?]+)"', h)) if x not in chemins]
        if not liens:
            break
        chemins += liens
        page += 1
    from concurrent.futures import ThreadPoolExecutor

    def un(c):
        try:
            return fiche_lr(c, now, limite)
        except Exception as ex:
            print("  fiche ignorée", c, ex)
            return None
    with ThreadPoolExecutor(max_workers=4) as ex:
        return [r for r in ex.map(un, chemins) if r]


# ---------- Source 4 : offices sous Woody/Apidae (Île de Ré, Rochefort Océan) : mêmes fiches JSON ----------
def req_texte(url):
    r = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(r, timeout=60) as f:
        return f.read().decode("utf-8", "replace")


def items_woody_json(base_url):
    """Île de Ré : API JSON de la playlist, ?page=N."""
    page = 1
    while page <= 60:
        try:
            d = json.loads(req_texte(f"{base_url}?page={page}"))
        except urllib.error.HTTPError:
            break
        for it in d.get("items", []):
            yield it
        if not d.get("hasNextPage"):
            break
        page += 1


def items_woody_html(list_url):
    """Rochefort : les fiches sont embarquées en JSON dans la page liste, ?listpage=N."""
    vus, page = set(), 1
    while page <= 60:
        try:
            h = req_texte(f"{list_url}?listpage={page}")
        except urllib.error.HTTPError:  # page au-delà de la dernière : fin de liste
            break
        nouveaux = 0
        for m in re.finditer(r'\{"contract":', h):
            try:
                it, _ = json.JSONDecoder().raw_decode(h[m.start():])
            except Exception:
                continue
            sid = it.get("sheetId")
            if sid and sid not in vus:
                vus.add(sid); nouveaux += 1
                yield it
        if not nouveaux:
            break
        page += 1


def source_woody(items, nom, now, limite):
    out = []
    for it in items:
        g = it.get("gps") or {}
        try:
            lat, lng = float(g["latitude"]), float(g["longitude"])
        except Exception:
            continue
        dates = []
        for d in it.get("dates") or []:
            try:
                s, e = d["start"], d["end"]
                jd = dt.date.fromisoformat(s["startDate"][:10]); jf = dt.date.fromisoformat((e.get("endDate") or s["startDate"])[:10])
            except Exception:
                continue
            hm = re.search(r"(\d{1,2}):(\d{2})", s.get("startTime") or "")
            h, mi = (int(hm.group(1)), int(hm.group(2))) if hm else (0, 0)
            b = dt.datetime(jd.year, jd.month, jd.day, h, mi, tzinfo=PARIS)
            if jf > jd:  # période : on la montre à partir d'aujourd'hui, sur sa durée restante
                fin = dt.datetime(jf.year, jf.month, jf.day, 23, 59, tzinfo=PARIS)
                if fin < now:
                    continue
                b = max(b, now.astimezone(PARIS).replace(hour=h, minute=mi, second=0, microsecond=0)) if hm else max(b, now.astimezone(PARIS).replace(hour=0, minute=0, second=0, microsecond=0))
                e2 = fin
            else:
                e2 = b + dt.timedelta(hours=2 if hm else 24)
            if e2 < now or b > limite:
                continue
            dates.append((b, e2, bool(hm)))
        lignes = [x.strip() for x in (it.get("address") or "").split("\n") if x.strip()]
        lignes = [x for x in lignes if not re.fullmatch(r"\d{5}", x)]
        lieu = lignes[0] if len(lignes) > 1 else ""
        adresse = ", ".join(lignes[1:] if len(lignes) > 1 else lignes)
        commune = it.get("town") or ""
        img = ((it.get("img") or {}).get("url") or {}).get("landscape") or ""
        out.append({
            "cle": ("wre" if "Ré" in nom else "wro") + str(it.get("sheetId")), "titre": propre(it.get("title")), "court": propre(it.get("slogan") or ""),
            "long": propre(it.get("description") or it.get("desc")), "mots": it.get("type") or "", "dates": dates[:8],
            "lieu": lieu, "adresse": adresse, "commune": commune, "lat": lat, "lng": lng, "tarif": "",
            "image": img, "lien": it.get("link") or "", "site_lieu": it.get("website") or "",
            "tel_lieu": ((it.get("phone") or {}).get("number") or ""), "source": f"Office de tourisme {nom}",
            "lieu_id": ("w" + re.sub(r"\W+", "", (lieu + commune).lower())[:40]) if lieu else "", "lieu_texte": "",
        })
    return out


# ---------- Source 5 : Saintes (plugin « Bridge », cartes par catégorie, ?brpa=N) ----------
SAINTES = "https://www.saintes-tourisme.fr"
SAINTES_CATEGORIES = ["concerts-et-festivals", "theatre-et-spectacles", "expositions-et-conferences", "visites-guidees", "ateliers-et-cours",
                      "decouvertes-et-sorties-nature", "evenements-sportifs", "festivites-locales-et-feux-dartifice", "autres-manifestations", "evenements-incontournables", "marches-et-foires"]


def date_fr(m):
    mois = MOIS.get(m.group(2).lower())
    return dt.date(int(m.group(3)), mois, int(m.group(1))) if mois else None


_COMM = {}


def COMMUNES():
    if not _COMM:
        for n, la, lo, *_ in json.load(open(os.path.join(ROOT, "data", "communes-17.json"), encoding="utf-8")):
            _COMM[n.lower()] = (la, lo)
    return _COMM


def pages_saintes():
    for cat in SAINTES_CATEGORIES:
        for page in range(1, 40):
            try:
                h = req_texte(f"{SAINTES}/agenda/{cat}/?product_codes=&item_template=carte3&brpa={page}")
            except urllib.error.HTTPError:
                break
            if '<article class="ficheproduit' not in h:
                break
            yield cat, h


def source_saintes(now, limite):
    return source_bridge(pages_saintes(), SAINTES, "Saintes", "wsa", now, limite)


# ---------- Source 8 : Jonzac Haute-Saintonge (même plugin Bridge, mais cartes servies par l'API REST) ----------
JONZAC = "https://www.jonzac-haute-saintonge.com"


def pages_jonzac():
    derniere = 1
    page = 1
    while page <= derniere and page <= 40:
        r = urllib.request.Request(f"{JONZAC}/wp-json/dnbridge/v1/br-liste?id=236&webListId=236&lang=fr&brpa={page}&item_template=carte3", headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(r, timeout=60) as f:
            brut = f.read()
        try:
            txt = brut.decode("utf-8")
        except UnicodeDecodeError:
            txt = brut.decode("cp1252", "replace")
        d = json.loads(txt)
        derniere = int(d.get("lastPage") or 1)
        yield "", d.get("html") or ""
        page += 1


def source_jonzac(now, limite):
    return source_bridge(pages_jonzac(), JONZAC, "Jonzac Haute-Saintonge", "wjz", now, limite)


def source_bridge(pages, base, label, pre, now, limite):
    groupes = {}
    for cat, h in pages:
        cartes = re.split(r'(?=<article class="ficheproduit)', h)[1:]
        if True:
            for c in cartes:
                pid = (re.search(r'data-dnc-produit="(\d+)"', c) or [None, None])[1]
                lat, lng = re.search(r'data-dnc-lat="(-?[\d.]+)"', c), re.search(r'data-dnc-lon="(-?[\d.]+)"', c)
                m = re.search(r'class="uk-h4 sous-titre[^"]*">(.*?)</div></div></div>', c, re.S) or re.search(r'class="uk-h4 sous-titre[^"]*">(.*?)(?=<div class="commentaire|</div>\s*</div>\s*</div>)', c, re.S)
                com0 = html.unescape((re.search(r'class="surtitre.*?itemTextValue[^>]*>([^<]*)<', c, re.S) or [None, ""])[1]).strip()
                if not (lat and lng) and com0:  # pas de GPS sur la carte (Jonzac) : position de la commune
                    cp = COMMUNES().get(com0.lower())
                    if cp:
                        lat, lng = (type("M", (), {"group": lambda self, i, v=cp[0]: v})(), type("M", (), {"group": lambda self, i, v=cp[1]: v})())
                if not (pid and lat and lng and m):
                    continue
                st = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "|", m.group(1))))
                dd = list(re.finditer(r"(\d{1,2})(?:er)? ([a-zéûôèà]+) (\d{4})", st))
                if not dd:
                    continue
                d1 = date_fr(dd[0]); d2 = date_fr(dd[1]) if len(dd) > 1 else d1
                if not d1:
                    continue
                if d2 and (d2 - d1).days > 45:  # période très longue = exposition permanente : ignorée
                    continue
                hm = re.search(r"\b(\d{1,2}) ?h ?(\d{2})?", st[dd[-1].end():])
                h0, mi = (int(hm.group(1)), int(hm.group(2) or 0)) if hm else (0, 0)
                b = dt.datetime(d1.year, d1.month, d1.day, h0, mi, tzinfo=PARIS)
                if d2 and d2 > d1:
                    e = dt.datetime(d2.year, d2.month, d2.day, 23, 59, tzinfo=PARIS)
                    b = max(b, now.astimezone(PARIS).replace(hour=h0, minute=mi, second=0, microsecond=0)) if e >= now else b
                else:
                    e = b + dt.timedelta(hours=2 if hm else 24)
                if e < now or b > limite:
                    continue
                com = (re.search(r'class="surtitre.*?itemTextValue[^>]*>([^<]*)<', c, re.S) or [None, ""])[1].strip()
                lien = (re.search(r'href="(/agenda/[^"]+)"', c) or [None, ""])[1]
                img = (re.search(r'file=(https://static\.apidae[^"&]+)', c) or [None, ""])[1]
                com_txt = (re.search(r'class="commentaire.*?itemTextValue[^>]*>([^<]*)<', c, re.S) or [None, ""])[1]
                g = groupes.setdefault(pid, {
                    "cle": pre + pid, "titre": propre((re.search(r'data-dnc-name="([^"]*)"', c) or re.search(r'bridge_link_fiche_titre"[^>]*>(.*?)</a>', c, re.S) or [None, ""])[1]), "court": propre(com_txt), "long": "", "mots": cat.replace("-", " "),
                    "dates": [], "lieu": "", "adresse": "", "commune": html.unescape(com), "lat": float(lat.group(1)), "lng": float(lng.group(1)), "tarif": "",
                    "image": img, "lien": base + lien, "site_lieu": "", "tel_lieu": "", "source": "Office de tourisme " + label, "lieu_id": "", "lieu_texte": "",
                })
                if (b, e, bool(hm)) not in g["dates"]:
                    g["dates"].append((b, e, bool(hm)))
    return list(groupes.values())


# ---------- Source 6 : Île d'Oléron – Marennes (Drupal, fiches avec JSON-LD Event) ----------
OLE = "https://www.ile-oleron-marennes.com"


def fiche_oleron(url, jour, mois, now, limite):
    h = req_texte(OLE + url)
    ev = None
    for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', h, re.S):
        try:
            for o in json.loads(b):
                if o.get("@type") == "Event":
                    ev = o
        except Exception:
            pass
    if not ev:
        return None
    loc = ev.get("location") or {}
    geo = loc.get("geo") or {}
    if not geo.get("latitude"):
        return None
    try:
        s = dt.date.fromisoformat(ev["startDate"][:10]); f = dt.date.fromisoformat((ev.get("endDate") or ev["startDate"])[:10])
    except Exception:
        return None
    if (f - s).days > 45:  # ouvert à l'année : pas une sortie
        return None
    t = re.sub(r"<[^>]+>", " ", h.split("content-ouverture", 1)[1][:1500]) if "content-ouverture" in h else ""
    hm = re.search(r"\b(\d{1,2})(?:h|:) ?(\d{2})?", t)
    h0, mi = (int(hm.group(1)), int(hm.group(2) or 0)) if hm else (0, 0)
    an = now.astimezone(PARIS).year
    d0 = dt.date(an, mois, jour)
    if d0 < now.astimezone(PARIS).date() - dt.timedelta(days=1):
        d0 = dt.date(an + 1, mois, jour)
    b = dt.datetime(d0.year, d0.month, d0.day, h0, mi, tzinfo=PARIS)
    e = dt.datetime(f.year, f.month, f.day, 23, 59, tzinfo=PARIS) if f > d0 else b + dt.timedelta(hours=2 if hm else 24)
    if e < now or b > limite:
        return None
    adr = loc.get("address") or {}
    img = ev.get("image") or [""]
    return {
        "cle": "wol" + re.sub(r"\W", "", url)[-40:],
        "titre": propre(ev.get("name")), "court": propre(ev.get("description")), "long": "", "mots": "",
        "dates": [(b, e, bool(hm))], "lieu": loc.get("name") or "", "adresse": adr.get("streetAddress") or "", "commune": adr.get("addressLocality") or "",
        "lat": float(geo["latitude"]), "lng": float(geo["longitude"]), "tarif": "Gratuit" if ev.get("isAccessibleForFree") else "",
        "image": img[0] if isinstance(img, list) and img else "", "lien": ev.get("url") or OLE + url, "site_lieu": "", "tel_lieu": "",
        "source": "Office de tourisme Île d'Oléron – Marennes", "lieu_id": "", "lieu_texte": "",
    }


def source_oleron(now, limite):
    cartes, vus, page = [], set(), 0
    while page < 40:
        try:
            h = req_texte(f"{OLE}/agenda-des-manifestations" + (f"?page={page}" if page else ""))
        except urllib.error.HTTPError as ex:
            if ex.code == 404 and page:  # le site répond 404 après la dernière page (avant : page vide)
                break
            raise
        nouveaux = 0
        for m in re.finditer(r'data-id="(\d+)"[^>]*data-url="([^"]+)".*?<div class="day">(\d+)</div><div>(\d+)</div>', h, re.S):
            if m.group(1) in vus:
                continue
            vus.add(m.group(1)); nouveaux += 1
            cartes.append((m.group(2), int(m.group(3)), int(m.group(4))))
        if not nouveaux:
            break
        page += 1
    from concurrent.futures import ThreadPoolExecutor

    def un(c):
        try:
            return fiche_oleron(c[0], c[1], c[2], now, limite)
        except Exception as ex:
            print("  fiche Oléron ignorée", c[0], ex)
            return None
    with ThreadPoolExecutor(max_workers=4) as ex:
        return [r for r in ex.map(un, cartes) if r]


# ---------- Source 9 : DATAtourisme (open data national, Licence Ouverte 2.0) : fichier de la Nouvelle-Aquitaine, mis à jour chaque nuit ----------
# Source des données : DATAtourisme / data.gouv.fr. Mentionner « Source : DATAtourisme, Licence Ouverte 2.0 » dans l'app.
DT_DATASET = "https://www.data.gouv.fr/api/1/datasets/5b598be088ee387c0c353714/"
DT_FICHIER = "datatourisme-reg-naq.csv"
def reparer_accents(t, noms=None):
    """Le fichier DATAtourisme contient des accents détruits (caractère U+FFFD). On retrouve le nom dans notre liste de communes ; sinon « é »."""
    if "�" not in t:
        return t
    if noms:
        motif = re.compile("^" + ".{1,2}".join(re.escape(x) for x in re.split("�+", t)) + "$", re.I)
        for n in noms:
            if motif.match(n):
                return n
    return re.sub("�+", "é", t)


def _periodes_dt(texte, now, limite):
    out = []
    for m in re.finditer(r"(\d{4})-(\d{2})-(\d{2})<->(\d{4})-(\d{2})-(\d{2})", texte or ""):
        try:
            a = dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            b = dt.date(int(m.group(4)), int(m.group(5)), int(m.group(6)))
        except ValueError:
            continue
        if b < a:  # fin avant début : année de fin oubliée (ex. 19/12 -> 03/01)
            b = b.replace(year=b.year + 1)
        if (b - a).days > 45:  # très longue période = ouvert à l'année : pas une sortie
            continue
        d0, d1 = now.astimezone(PARIS).date(), limite.astimezone(PARIS).date()
        if b < d0 or a > d1:
            continue
        out.append((a, b))
    return out


def source_datatourisme(now, limite):
    import csv, tempfile
    api = json.loads(req_texte(DT_DATASET))
    url = next(r["url"] for r in api["resources"] if r["title"] == DT_FICHIER)
    csv.field_size_limit(10 ** 8)
    noms = list(COMMUNES_NOMS())
    recs = []
    with tempfile.NamedTemporaryFile("wb", suffix=".csv", delete=False) as tmp:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as f:
            while True:
                bloc = f.read(1 << 20)
                if not bloc:
                    break
                tmp.write(bloc)
    try:
        with open(tmp.name, encoding="utf-8", errors="replace", newline="") as f:
            for r in csv.DictReader(f):
                cats = r["Categories_de_POI"]
                if "EntertainmentAndEvent" not in cats:
                    continue
                ps = _periodes_dt(r["Periodes_regroupees"], now, limite)
                if not ps:
                    continue
                titre = propre(reparer_accents(r["Nom_du_POI"]))
                if not titre or MARCHE_HEBDO.search(titre):
                    continue
                try:
                    lat, lng = float(r["Latitude"]), float(r["Longitude"])
                except ValueError:
                    continue
                cp, _, com = (r["Code_postal_et_commune"] or "").partition("#")
                com = reparer_accents(com.strip(), noms)
                lien = next((u for u in re.findall(r"https?://[^\s#|]+", r["Contacts_du_POI"] or "") if "facebook.com" not in u), "")
                mots = " ".join(sorted({c.split("#")[-1].split("/")[-1] for c in cats.split("|") if "ontology" in c} - {"PointOfInterest", "EntertainmentAndEvent", "Product"}))
                crea = reparer_accents(r["Createur_de_la_donnee"], None).strip()
                dates = []
                for a, b in sorted(ps)[:8]:
                    d0 = dt.datetime(a.year, a.month, a.day, tzinfo=PARIS)
                    d1 = dt.datetime(b.year, b.month, b.day, 23, 59, tzinfo=PARIS)
                    dates.append((max(d0, now.astimezone(PARIS).replace(hour=0, minute=0, second=0, microsecond=0)), d1, False))
                recs.append({
                    "cle": "dt" + r["URI_ID_du_POI"].rsplit("/", 1)[-1][:13], "titre": titre, "court": propre(reparer_accents(r["Description"])), "long": "",
                    "mots": mots, "dates": dates, "lieu": "", "adresse": propre(reparer_accents(r["Adresse_postale"])), "commune": com, "lat": lat, "lng": lng,
                    "tarif": "", "image": "", "lien": lien, "site_lieu": "", "tel_lieu": "", "source": "DATAtourisme · " + crea, "lieu_id": "", "lieu_texte": "",
                })
    finally:
        os.unlink(tmp.name)
    return recs


# ---------- Source 10 : Office de tourisme de Bordeaux Métropole (site Drupal, une fiche par sortie avec schema.org Event + coordonnées) ----------
BX = "https://www.bordeaux-tourisme.com"


def source_bordeaux(now, limite):
    from concurrent.futures import ThreadPoolExecutor
    h = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130 Safari/537.36"}

    def page(u):
        with urllib.request.urlopen(urllib.request.Request(u, headers=h), timeout=60) as r:
            return r.read().decode("utf-8", "replace")

    slugs = []
    for p in range(0, 30):  # l'agenda complet est paginé par 60 ; on s'arrête à la première page vide
        s = page(f"{BX}/agenda?page={p}")
        neuf = [x for x in dict.fromkeys(re.findall(r'href="/agenda/([a-z0-9-]+)"', s)) if x not in slugs]
        if not neuf:
            break
        slugs += neuf

    def fiche(slug):
        try:
            s = page(f"{BX}/agenda/{slug}")
        except Exception:
            return None
        ev = None
        for m in re.finditer(r'application/ld\+json[^>]*>(.*?)</script>', s, re.S):
            try:
                j = json.loads(m.group(1))
            except ValueError:
                continue
            if isinstance(j, dict) and j.get("@type") == "Event":
                ev = j
        la = re.search(r'data-lat="(-?[\d.]+)"\s*data-lng="(-?[\d.]+)"', s)
        if not ev or not ev.get("startDate") or not la:
            return None
        b = dt.datetime.fromisoformat(ev["startDate"]).astimezone(PARIS)
        e = dt.datetime.fromisoformat(ev.get("endDate") or ev["startDate"]).astimezone(PARIS)
        if e < now or b > limite:
            return None
        heure = (b.hour, b.minute) != (0, 0) and (e - b) < dt.timedelta(days=1)
        if not heure:
            e = e.replace(hour=23, minute=59)
        b = max(b, now.astimezone(PARIS).replace(hour=0, minute=0, second=0, microsecond=0)) if not heure else b
        loc = ev.get("location") or {}
        adr = loc.get("address") or {}
        img = ev.get("image") or []
        return {
            "cle": "bx" + slug[:40], "titre": propre(ev.get("name")), "court": propre(ev.get("description")), "long": "", "mots": "",
            "dates": [(b, e, heure)], "lieu": propre(loc.get("name")) if loc.get("name") != ev.get("name") else "",
            "adresse": propre(adr.get("streetAddress")), "commune": propre(adr.get("addressLocality")) or "Bordeaux",
            "lat": float(la.group(1)), "lng": float(la.group(2)), "tarif": "", "image": img[0] if isinstance(img, list) and img else "",
            "lien": f"{BX}/agenda/{slug}", "site_lieu": "", "tel_lieu": "", "source": "Office de tourisme de Bordeaux Métropole",
            "lieu_id": "", "lieu_texte": "",
        }

    with ThreadPoolExecutor(max_workers=4) as ex:  # 4 à la fois : on reste poli avec leur serveur
        return [r for r in ex.map(fiche, slugs) if r and r["titre"]]


def COMMUNES_NOMS():
    return [c[0] for c in json.load(open(os.path.join(ROOT, "data", "communes.json"), encoding="utf-8"))]


SOURCES = [
    ("OpenAgenda", lambda now, lim: source_openagenda(now, lim)),
    ("Saintes", lambda now, lim: source_saintes(now, lim)),
    ("Jonzac Haute-Saintonge", lambda now, lim: source_jonzac(now, lim)),
    ("Oléron-Marennes", lambda now, lim: source_oleron(now, lim)),
    ("Île de Ré", lambda now, lim: source_woody(items_woody_json("https://www.iledere.com/api/render/website_v2/iledere/playlist/56114/fr_FR/json"), "Île de Ré", now, lim)),
    ("Rochefort Océan", lambda now, lim: source_woody(items_woody_html("https://www.rochefort-ocean.com/organiser/agenda/agenda-complet"), "Rochefort Océan", now, lim)),
    ("La Rochelle", lambda now, lim: source_larochelle(now, lim)),
    ("Royan Atlantique", lambda now, lim: source_wpetourisme("https://www.royanatlantique.fr", 10854, "Royan Atlantique", now, lim)),
    ("Bordeaux Métropole", lambda now, lim: source_bordeaux(now, lim)),
    ("DATAtourisme", lambda now, lim: source_datatourisme(now, lim)),  # en dernier : nos connecteurs ont la priorité en cas de doublon
]


def main():
    now = dt.datetime.now(dt.timezone.utc)
    limite = now + dt.timedelta(days=HORIZON_DAYS)
    events, lieux, rejets = [], {}, {"exclu": 0, "hors_sujet": 0, "hors_periode": 0, "doublon": 0}
    seen, par_source = set(), {}
    for nom, fn in SOURCES:
        try:
            recs = fn(now, limite)
        except Exception as ex:
            print(f"! source {nom} en échec : {ex}")
            continue
        n0 = len(events)
        for r in recs:
            titre = r["titre"]
            if EXCLUS.search(titre) or EXCLUS.search(r["court"]):
                rejets["exclu"] += 1; continue
            if HORS_SUJET.search(titre) or HORS_SUJET.search(r["court"]):
                rejets["hors_sujet"] += 1; continue
            if not r["dates"]:
                rejets["hors_periode"] += 1; continue
            dates = sorted(r["dates"])
            key = (re.sub(r"\W+", "", titre.lower()), dates[0][0].astimezone(PARIS).date().isoformat(), re.sub(r"\W+", "", (r["commune"] or "").lower()))
            if key in seen:
                rejets["doublon"] += 1; continue
            seen.add(key)
            texte = r["long"] or r["court"]
            if len(texte) > 350:
                texte = texte[:347].rsplit(" ", 1)[0] + "…"
            events.append({
                "id": r["cle"], "titre": titre, "texte": texte, "genre": classer(titre, f"{r['court']} {r['long']} {r['mots']}"),
                "dates": [[b.isoformat(), e.isoformat(), 1 if h else 0] for b, e, h in dates[:8]],
                "lieu": r["lieu"], "adresse": r["adresse"], "commune": r["commune"], "lat": r["lat"], "lng": r["lng"],
                "tarif": r["tarif"], "image": r["image"], "lien": r["lien"], "site_lieu": r["site_lieu"], "tel_lieu": r["tel_lieu"], "source": r["source"],
            })
            if r["lieu_id"] and r["lieu_id"] not in lieux:
                lieux[r["lieu_id"]] = {"id": r["lieu_id"], "nom": r["lieu"], "adresse": r["adresse"], "commune": r["commune"], "lat": r["lat"], "lng": r["lng"],
                                       "site": r["site_lieu"], "tel": r["tel_lieu"], "texte": r["lieu_texte"]}
        par_source[nom] = len(events) - n0
    if len(events) < 300:  # garde-fou : si trop de sources tombent, on ne remplace pas les données
        sys.exit(f"Seulement {len(events)} sorties : données non écrites")
    out = convertir(events, now)
    aujourdhui = now.astimezone(PARIS).date().isoformat()
    out = [x for x in out if x["fin"] >= aujourdhui]  # sorties dépassées : retirées du fichier
    vus, uniques = set(), []  # même titre, mêmes dates, même commune venant de deux sources : on garde la première (nos connecteurs passent avant DATAtourisme)
    for x in out:
        k = (re.sub(r"\W+", "", x["titre"].lower()), x["debut"], x["fin"], re.sub(r"\W+", "", (x.get("commune") or "").lower()))
        if k not in vus:
            vus.add(k); uniques.append(x)
    out = uniques
    meta = {"maj": now.astimezone(PARIS).isoformat(timespec="minutes"), "source": "offices de tourisme", "nb": len(out)}
    json.dump({"meta": meta, "sorties": out}, open(os.path.join(ROOT, "data", "offices.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    from collections import Counter
    print(f"{len(out)} sorties écrites ; par source : {par_source} ; rejets : {rejets}")
    print(Counter(e["genre"] for e in out))


# ---------- Conversion vers le format de l'app : une entrée par date, 4 genres (art, culture, nature, sport) ----------
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from importer_sorties import genre as genre_site  # mêmes mots-clés que pour les sorties du site

GENRE_APP = {"concert": "art", "expo": "art", "festival": "art", "balade": "nature", "nature": "nature", "sport": "sport"}


def genre_app(e):
    g = genre_site({"titre": e["titre"], "lieu": e["lieu"], "texte": e["texte"]})
    if g != "culture":
        return g
    if e["genre"] == "cine":
        return "art" if re.search(r"cin[ée]|film|projection|court-m", e["titre"], re.I) else "culture"
    return GENRE_APP.get(e["genre"], "culture")


def convertir(events, now):
    out = []
    for e in events:
        base = dict(titre=e["titre"], texte=e["texte"], lieu=e["lieu"], commune=e["commune"], lat=e["lat"], lng=e["lng"],
                    lien=e["lien"], source=e["source"])
        base["genre"] = genre_app(e)
        for n, (b, f, h) in enumerate(e["dates"]):
            b, f = dt.datetime.fromisoformat(b).astimezone(PARIS), dt.datetime.fromisoformat(f).astimezone(PARIS)
            out.append(dict(base, id=f"of-{e['id']}-{n}", debut=b.date().isoformat(), fin=max(f.date(), b.date()).isoformat(),
                            heure=f"{b.hour:02d}:{b.minute:02d}" if h else ""))
    out.sort(key=lambda x: (x["debut"], x["heure"]))
    return out


if __name__ == "__main__":
    main()
