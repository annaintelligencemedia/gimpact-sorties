"""Met à jour data/sorties.json à partir des sorties publiées sur g-impact.autonomus.fr.

Usage (depuis le dossier de l'app) :  python scripts/importer_sorties.py
Sans dépendance : Python 3 et la commande curl. Une requête toutes les 8 secondes.
Les sorties sont lues pour quelques communes centrales, puis fusionnées sans doublon.
"""
import datetime, html, json, os, re, subprocess, time, unicodedata, urllib.parse

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CENTRES = ['Rochechouart', 'Saint-Junien', 'Confolens', 'Bellac', 'Limoges', 'Nontron',
           'Saint-Yrieix-la-Perche', 'Eymoutiers']
MOIS = {'janvier': 1, 'février': 2, 'mars': 3, 'avril': 4, 'mai': 5, 'juin': 6, 'juillet': 7,
        'août': 8, 'septembre': 9, 'octobre': 10, 'novembre': 11, 'décembre': 12}

# Genres : art > sport > nature > culture. L'artisanat n'est pas de l'art.
ART = ['théâtre', 'theatre', 'spectacle', 'concert', 'musique', 'chorale', 'chant', 'danse', 'cirque',
       'opéra', 'opera', 'cinéma', 'cinema', 'projection', 'film', 'exposition', 'expo ', 'vernissage',
       'peinture', 'sculpture', 'photograph', 'dessin', 'arts plastiques', 'galerie', 'marionnette',
       'conte', 'humour', 'comédie', 'lecture', 'récital', 'jazz', 'cie ', 'compagnie', 'clown']
ARTISANAT = ['artisan', 'poterie', 'céramique', 'vannerie', 'couture', 'tricot', 'email sur cuivre',
             'émail', 'papier ciseaux', 'emballer', 'bricolage', 'tissage', 'maroquinerie']
SPORT = ['course', 'trail', 'foot', 'rugby', 'basket', 'tournoi', 'cyclo', 'vélo', 'natation', 'tennis',
         'badminton', 'pétanque', 'escalade', 'gym', 'marche nordique', 'handball', 'judo']
NATURE = ['nature', 'naturalist', 'oiseau', 'randonn', 'balade', 'promenade', 'forêt', 'faune', 'flore',
          'plantes', 'étang', 'cueillette', 'champignon', 'astronomie', 'étoiles filantes', 'habitants de la']


def norm(s):
    return unicodedata.normalize('NFD', s).encode('ascii', 'ignore').decode().lower().replace("'", ' ').replace('-', ' ').strip()


def genre(e):
    t = (e['titre'] + ' ' + e['lieu']).lower()
    tout = t + ' ' + e['texte'].lower()
    if any(k in tout for k in ARTISANAT):
        art = False
    else:
        art = any(k in t for k in ART) or ('cie ' in tout[:200])
    if art:
        return 'art'
    if any(k in t for k in SPORT):
        return 'sport'
    if any(k in t for k in NATURE):
        return 'nature'
    return 'culture'


def lire(commune):
    url = 'https://g-impact.autonomus.fr/sorties/?commune=' + urllib.parse.quote(commune)
    r = subprocess.run(['curl', '-s', '-m', '60', '-L', '-w', '\n%{http_code}', url], capture_output=True)
    sortie = r.stdout.decode('utf-8', 'replace')
    corps, code = sortie.rsplit('\n', 1)
    return corps if code == '200' else None


def analyser(h, aujourdhui):
    def annee(m, d):
        y = aujourdhui.year
        return y if datetime.date(y, m, d) >= aujourdhui - datetime.timedelta(days=60) else y + 1
    out = []
    for tag, titre, reste in re.findall(r'<article class="gi-card"><span class="gi-tag">(.*?)</span>.*?<h3>(.*?)</h3>(.*?)</article>', h, flags=re.S):
        ps = re.findall(r'<p>(.*?)</p>', reste, flags=re.S)
        texte = html.unescape(re.sub(r'<br\s*/?>', ' ', ps[0])).strip() if ps else ''
        m = re.search(r'class="gi-meta">(.*?)</p>', reste, flags=re.S)
        meta = html.unescape(m.group(1)).strip() if m else ''
        l = re.search(r'href="(http[^"]+)"', reste)
        dates = [datetime.date(annee(MOIS[mo], int(d)), MOIS[mo], int(d))
                 for d, mo in re.findall(r'(\d{1,2})(?:er)?\s+([a-zéûèô]+)', tag) if mo in MOIS]
        if not dates:
            continue
        mm = re.match(r'^(.*?)\s*\((\d{2,3})\)\s*$', meta)
        reste_meta = (mm.group(1) if mm else meta).lstrip('· ').strip()
        parties = reste_meta.split(' · ')
        commune = parties[-1].strip()
        avant = parties[0].strip() if len(parties) > 1 else ''
        heure = ''
        h1 = re.match(r'^(\d{1,2})(?:h|:)(\d{2})?(?:\s*-\s*\d{1,2}(?:h|:)\d{0,2})?\s*(.*)$', avant)
        if h1:
            heure = '%02d:%s' % (int(h1.group(1)), h1.group(2) or '00')
            avant = h1.group(3).strip()
        out.append(dict(titre=html.unescape(re.sub(r'<.*?>', '', titre)).strip(), texte=texte,
                        debut=dates[0].isoformat(), fin=dates[-1].isoformat(), heure=heure, lieu=avant,
                        commune=commune, lien=l.group(1) if l else ''))
    return out


def main():
    communes = json.load(open(os.path.join(RACINE, 'data', 'communes.json'), encoding='utf-8'))
    idx = {}
    for n, la, lo, *_ in communes:
        idx.setdefault(norm(n), (n, la, lo))
    vus = {}
    aujourdhui = datetime.date.today()
    for c in CENTRES:
        h = lire(c)
        if h is None:
            print('Échec pour', c)
        else:
            for e in analyser(h, aujourdhui):
                vus.setdefault((norm(e['titre']), e['debut'], norm(e['commune'])), e)
        time.sleep(8)
    sorties = []
    for i, e in enumerate(sorted(vus.values(), key=lambda x: x['debut'])):
        pos = idx.get(norm(e['commune']))
        if not pos:
            print('Commune inconnue, ignorée :', e['commune'], '-', e['titre'])
            continue
        e.update(id='gi-%03d' % (i + 1), genre=genre(e), commune=pos[0], lat=pos[1], lng=pos[2])
        sorties.append(e)
    meta = {'exemple': False, 'maj': aujourdhui.isoformat(), 'source': 'g-impact.autonomus.fr'}
    json.dump({'meta': meta, 'sorties': sorties}, open(os.path.join(RACINE, 'data', 'sorties.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print(len(sorties), 'sorties écrites')


if __name__ == '__main__':
    main()
