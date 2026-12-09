#!/usr/bin/env python3
"""Lieux de toute la Nouvelle-Aquitaine depuis DATAtourisme (data.gouv.fr, Licence Ouverte 2.0, gratuit, sans clé).
Ajoute à data/lieux.json des lieux d'id d-... : monuments, musées, médiathèques, parcs, plages, forêts, points de vue...
Garde les lieux faits à la main (l-...) et ceux d'OpenStreetMap (o-...) ; remplace les anciens d-...
Usage : python scripts/lieux_dt.py [--csv fichier.csv]   (sans --csv : télécharge le fichier, ~60 Mo)
"""
import argparse, csv, json, os, re, sys, tempfile, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import offices  # réutilise le téléchargement et la réparation des accents

# (type de l'app, libellé) selon la catégorie DATAtourisme ; le premier qui correspond gagne
CATS = [
    ('artistique', 'Museum', 'Musée'), ('artistique', 'InterpretationCentre', "Centre d'interprétation"),
    ('tierslieu', 'Library', 'Médiathèque'),
    ('monument', 'Castle', 'Château'), ('monument', 'Abbey', 'Abbaye'), ('monument', 'Church', 'Église'), ('monument', 'Chapel', 'Chapelle'),
    ('monument', 'Convent', 'Couvent'), ('monument', 'Cloister', 'Cloître'), ('monument', 'Temple', 'Temple'), ('monument', 'Calvary', 'Calvaire'),
    ('monument', 'ReligiousSite', 'Site religieux'), ('monument', 'RemarkableBuilding', 'Édifice remarquable'),
    ('monument', 'RemembranceSite', 'Lieu de mémoire'), ('monument', 'CityHeritage', 'Patrimoine urbain'),
    ('monument', 'ArcheologicalSite', 'Site archéologique'), ('monument', 'MegalithDolmenMenhir', 'Mégalithe'), ('monument', 'Ruins', 'Ruines'),
    ('monument', 'DefenceSite', 'Site fortifié'), ('monument', 'Tower', 'Tour'), ('monument', 'Mill', 'Moulin'),
    ('monument', 'TechnicalHeritage', 'Patrimoine technique'),
    ('nature', 'Beach', 'Plage'), ('nature', 'Forest', 'Forêt'), ('nature', 'PointOfView', 'Point de vue'), ('nature', 'Waterfall', 'Cascade'),
    ('nature', 'CaveSinkholeOrAven', 'Grotte'), ('nature', 'Dune', 'Dune'), ('nature', 'IslandPeninsula', 'Île'),
    ('nature', 'ParkAndGarden', 'Parc ou jardin'), ('nature', 'NaturalHeritage', 'Site naturel'),
]
EXCLUS = {'EntertainmentAndEvent', 'Store', 'FoodEstablishment', 'Restaurant', 'Product', 'BoutiqueOrLocalShop', 'IceCreamShop', 'Bakery',
          'CafeOrTeahouse', 'LocalProductsShop', 'Accommodation', 'Hotel', 'Camping', 'CampingAndCaravanning', 'Guesthouse', 'RentalAccommodation',
          'Tour', 'Producer', 'TastingProvider', 'ServiceProvider', 'ActivityProvider'}
MOTS = [(r'Ch.teau', 'Château'), (r'For.t', 'Forêt'), (r'\b.le\b', 'Île'), (r'P.che', 'Pêche'), (r'\b.glise', 'Église'),
        (r'Mus.e', 'Musée'), (r'M.diath.que', 'Médiathèque'), (r'Cath.drale', 'Cathédrale'), (r'Abbaye', 'Abbaye')]


def propre(t):
    t = re.sub(r'\s+', ' ', (t or '').replace('��', '�')).strip()
    for motif, bon in MOTS:  # â, ê, î : le fichier source a détruit certains accents
        t = re.sub(motif.replace('.', '�'), bon, t)
    return t


def telecharger():
    api = json.loads(offices.req_texte(offices.DT_DATASET))
    url = next(r['url'] for r in api['resources'] if r['title'] == offices.DT_FICHIER)
    tmp = tempfile.NamedTemporaryFile('wb', suffix='.csv', delete=False)
    with urllib.request.urlopen(urllib.request.Request(url, headers=offices.UA), timeout=300) as f:
        while True:
            bloc = f.read(1 << 20)
            if not bloc:
                break
            tmp.write(bloc)
    tmp.close()
    return tmp.name


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--csv')
    a = ap.parse_args()
    chemin_csv = a.csv or telecharger()
    csv.field_size_limit(10 ** 8)
    noms = offices.COMMUNES_NOMS()
    nouveaux, vus = [], set()
    with open(chemin_csv, encoding='utf-8', errors='replace', newline='') as f:
        for r in csv.DictReader(f):
            cats = {c.split('#')[-1] for c in (r['Categories_de_POI'] or '').split('|')}
            if cats & EXCLUS:  # événements, commerces, restaurants, hébergements : pas des lieux à visiter
                continue
            typ = lib = None
            for t, code, l in CATS:
                if code in cats:
                    typ, lib = t, l
                    break
            if not typ:
                continue
            nom = propre(offices.reparer_accents((r['Nom_du_POI'] or '').strip()))
            try:
                lat, lng = float(r['Latitude']), float(r['Longitude'])
            except ValueError:
                continue
            if not nom or len(nom) < 3 or '�' in nom:
                continue
            ident = 'd-' + r['URI_ID_du_POI'].rsplit('/', 1)[-1][:13]
            if ident in vus:
                continue
            vus.add(ident)
            _, _, com = (r['Code_postal_et_commune'] or '').partition('#')
            com = offices.reparer_accents(com.strip(), noms)
            desc = propre(offices.reparer_accents((r['Description'] or '').strip()))
            lien = next((u for u in re.findall(r'https?://[^\s#|]+', r['Contacts_du_POI'] or '') if 'facebook.com' not in u), '')
            lieu = {'id': ident, 'nom': nom, 'type': typ, 'texte': (desc[:160] if desc else lib), 'commune': com or '',
                    'lat': round(lat, 5), 'lng': round(lng, 5), 'src': 'dt', 'par': propre(offices.reparer_accents((r['Createur_de_la_donnee'] or '').strip()))}
            if lien:
                lieu['lien'] = lien
            nouveaux.append(lieu)
    if not a.csv:
        os.unlink(chemin_csv)
    cible = os.path.join(ROOT, 'data', 'lieux.json')
    base = json.load(open(cible, encoding='utf-8'))
    gardes = [l for l in base['lieux'] if not str(l['id']).startswith('d-')]

    def proche(x, y):
        return x['nom'].lower() == y['nom'].lower() and abs(x['lat'] - y['lat']) < .002 and abs(x['lng'] - y['lng']) < .002
    manuels = [l for l in gardes if not str(l['id']).startswith('o-')] + [l for l in gardes if str(l['id']).startswith('o-')]
    nouveaux = [n for n in nouveaux if not any(proche(n, m) for m in manuels)]
    if len(nouveaux) < 1000:
        sys.exit('Moins de 1000 lieux : fichier non modifié.')
    base['lieux'] = gardes + nouveaux
    base['meta'] = dict(base.get('meta', {}), dt='DATAtourisme, Licence Ouverte 2.0')
    json.dump(base, open(cible, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    stats = {}
    for n in nouveaux:
        stats[n['type']] = stats.get(n['type'], 0) + 1
    print('OK :', len(gardes), 'conservés +', len(nouveaux), 'DATAtourisme', stats)


if __name__ == '__main__':
    main()
