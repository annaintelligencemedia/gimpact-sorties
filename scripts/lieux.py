#!/usr/bin/env python3
"""Lieux de toute la Nouvelle-Aquitaine depuis OpenStreetMap (Overpass), gratuit, licence ODbL.
Écrit data/lieux.json : garde les lieux déjà présents (ids l-N, à la main) et ajoute les lieux OSM (ids o-...).
Usage : python scripts/lieux.py   (compter 5 à 15 minutes ; relancer de temps en temps, ex. une fois par mois)
"""
import json, os, re, sys, time, math, urllib.request, urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEPS = ['16', '17', '19', '23', '24', '33', '40', '47', '64', '79', '86', '87']
MIROIRS = ['https://overpass-api.de/api/interpreter', 'https://overpass.kumi.systems/api/interpreter',
           'https://overpass.private.coffee/api/interpreter']

REQUETE = """[out:json][timeout:240];
area["boundary"="administrative"]["admin_level"="6"]["ref:INSEE"="%s"]->.a;
(
 nwr(area.a)["name"]["historic"~"^(castle|fort|manor|monument|archaeological_site|city_gate|tower|ruins|chateau|memorial)$"];
 nwr(area.a)["name"]["tourism"="attraction"]["wikidata"];
 nwr(area.a)["name"]["heritage"]["wikidata"];
 nwr(area.a)["name"]["tourism"~"^(museum|gallery)$"];
 nwr(area.a)["name"]["amenity"~"^(arts_centre|theatre)$"];
 nwr(area.a)["name"]["office"="coworking"];
 nwr(area.a)["name"]["amenity"~"^(coworking_space|social_centre|makerspace)$"];
 nwr(area.a)["name"~"tiers.?lieu|fab ?lab|repair ?caf",i];
 nwr(area.a)["name"]["shop"="second_hand"];
 nwr(area.a)["name"]["amenity"="recycling"]["recycling_type"="centre"];
 nwr(area.a)["name"~"recyclerie|ressourcerie",i];
 nwr(area.a)["name"]["shop"="charity"];
 nwr(area.a)["name"]["amenity"="social_facility"]["social_facility"~"^(food_bank|soup_kitchen|clothing_bank)$"];
 nwr(area.a)["name"~"restos du c|secours (populaire|catholique)|croix.rouge|emma[uü]s|banque alimentaire",i];
 nwr(area.a)["name"]["office"="association"]["website"];
 nwr(area.a)["name"]["leisure"="nature_reserve"];
 nwr(area.a)["name"]["natural"~"^(beach|waterfall|cave_entrance)$"];
 nwr(area.a)["name"]["tourism"="viewpoint"];
 nwr(area.a)["name"]["leisure"~"^(garden|park)$"]["wikidata"];
);
out center tags;"""

LIBELLE = {'castle': 'Château', 'fort': 'Fort', 'manor': 'Manoir', 'monument': 'Monument', 'archaeological_site': 'Site archéologique',
           'city_gate': 'Porte de ville', 'tower': 'Tour', 'ruins': 'Ruines', 'chateau': 'Château', 'memorial': 'Mémorial',
           'museum': 'Musée', 'gallery': 'Galerie', 'arts_centre': "Centre d'art", 'theatre': 'Théâtre',
           'beach': 'Plage', 'waterfall': 'Cascade', 'cave_entrance': 'Grotte', 'viewpoint': 'Point de vue',
           'garden': 'Jardin', 'park': 'Parc', 'nature_reserve': 'Réserve naturelle'}


def appel(q):
    data = urllib.parse.urlencode({'data': q}).encode()
    for tour in range(4):
        for m in MIROIRS:
            try:
                req = urllib.request.Request(m, data, headers={'User-Agent': 'gimpact-sorties/1.0 (app gratuite)'})
                r = json.load(urllib.request.urlopen(req, timeout=300))
                if r.get('elements') and not str(r.get('remark', '')).startswith('runtime error'):
                    return r
                print('   réponse vide ou incomplète :', str(r.get('remark', ''))[:80], file=sys.stderr)
                time.sleep(10)
            except Exception as e:
                print('   miroir', m.split('/')[2], 'échec :', str(e)[:60], file=sys.stderr)
                time.sleep(5)
        time.sleep(45)
    return None


def classer(t):
    n = t.get('name', '')
    nl = n.lower()
    h, tr, am, sh, of, le, na = (t.get(k) for k in ('historic', 'tourism', 'amenity', 'shop', 'office', 'leisure', 'natural'))
    if sh == 'charity' or t.get('social_facility') in ('food_bank', 'soup_kitchen', 'clothing_bank') or re.search(r'restos du c|secours (populaire|catholique)|croix.rouge|emma[uü]s|banque alimentaire', nl):
        return 'caritatif', None
    if re.search(r'recyclerie|ressourcerie', nl) or sh == 'second_hand' or (am == 'recycling'):
        return 'recyclerie', None
    if of == 'coworking' or am in ('coworking_space', 'social_centre', 'makerspace') or re.search(r'tiers.?lieu|fab ?lab|repair ?caf', nl):
        return 'tierslieu', None
    if tr in ('museum', 'gallery') or am in ('arts_centre', 'theatre'):
        return 'artistique', tr or am
    if le == 'nature_reserve' or na in ('beach', 'waterfall', 'cave_entrance') or tr == 'viewpoint' or le in ('garden', 'park'):
        return 'nature', le or na or tr
    if h or tr == 'attraction' or t.get('heritage'):
        return 'monument', h
    if of == 'association':
        return 'association', None
    return None, None


def charger_communes():
    out = []
    for n, la, lo, dep in json.load(open(os.path.join(ROOT, 'data', 'communes.json'), encoding='utf-8')):
        out.append((n, la, lo))
    return out


def commune_proche(lat, lng, communes):
    best, bd = '', 1e9
    k = math.cos(math.radians(lat))
    for n, la, lo in communes:
        d = (la - lat) ** 2 + ((lo - lng) * k) ** 2
        if d < bd:
            best, bd = n, d
    return best


def main():
    communes = charger_communes()
    chemin = os.path.join(ROOT, 'data', 'lieux.json')
    base = json.load(open(chemin, encoding='utf-8'))
    anciens = [l for l in base['lieux'] if not str(l['id']).startswith('o-')]
    vus, nouveaux = set(), []
    for dep in DEPS:
        print('Département', dep, '…', flush=True)
        r = appel(REQUETE % dep)
        if r is None:
            sys.exit('Overpass ne répond pas pour le département ' + dep + '. Réessayez plus tard : rien n\'a été modifié.')
        n0 = len(nouveaux)
        for e in r['elements']:
            t = e.get('tags', {})
            lat = e.get('lat') or (e.get('center') or {}).get('lat')
            lng = e.get('lon') or (e.get('center') or {}).get('lon')
            if lat is None or not t.get('name'):
                continue
            typ, sous = classer(t)
            if not typ:
                continue
            ident = 'o-%s%s' % (e['type'][0], e['id'])
            if ident in vus:
                continue
            vus.add(ident)
            desc = (t.get('description') or '').strip()
            texte = desc[:160] if desc else LIBELLE.get(sous or '', '')
            lieu = {'id': ident, 'nom': t['name'].strip(), 'type': typ, 'texte': texte or '', 'commune': t.get('addr:city') or commune_proche(lat, lng, communes),
                    'lat': round(lat, 5), 'lng': round(lng, 5), 'src': 'osm'}
            site = t.get('website') or t.get('contact:website')
            if site and site.startswith('http'):
                lieu['lien'] = site
            nouveaux.append(lieu)
        print('  +', len(nouveaux) - n0, flush=True)
        time.sleep(5)
    # on retire les doublons avec les lieux faits à la main (même nom, moins de 150 m)
    def proche(a, b):
        return a['nom'].lower() == b['nom'].lower() and abs(a['lat'] - b['lat']) < .002 and abs(a['lng'] - b['lng']) < .002
    nouveaux = [n for n in nouveaux if not any(proche(n, a) for a in anciens)]
    if len(nouveaux) < 1000:
        sys.exit('Moins de 1000 lieux reçus : fichier non modifié (Overpass incomplet ?).')
    base['lieux'] = anciens + nouveaux
    base['meta'] = dict(base.get('meta', {}), osm='© contributeurs OpenStreetMap (ODbL)', maj=time.strftime('%Y-%m-%dT%H:%M'))
    json.dump(base, open(chemin, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('OK :', len(anciens), 'à la main +', len(nouveaux), 'OpenStreetMap')


if __name__ == '__main__':
    main()
