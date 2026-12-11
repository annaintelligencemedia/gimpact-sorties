(function () {
'use strict';

var LS = 'gi-sorties-etat';
var TYPES = {
  sorties: [['art', 'Arts', 'palette', '#DB2777'], ['culture', 'Événements', 'calendar-event', '#7C3AED'], ['nature', 'Nature', 'leaf', '#16A34A'], ['sport', 'Sport', 'run', '#2563EB']],
  lieux: [['monument', 'Monuments', 'building-castle', '#B45309'], ['tierslieu', 'Tiers-lieux', 'armchair', '#0891B2'],
    ['recyclerie', 'Recycleries', 'recycle', '#65A30D'], ['caritatif', 'Caritatifs', 'heart-handshake', '#DC2626'],
    ['association', 'Associations', 'users-group', '#7C3AED'], ['artistique', 'Arts', 'palette', '#DB2777'], ['nature', 'Nature', 'leaf', '#16A34A']]
};
function couleur(mode, code) {
  var t = TYPES[mode].filter(function (x) { return x[0] === code; })[0];
  return t ? t[3] : '#FF7420';
}
var DISTS = [['pied', '500 m à pied'], [5, '0-5 km'], [10, '6-10 km'], [20, '11-20 km'], [30, '+20 km'], ['tout', 'Toutes']];

var etat = {
  commune: { nom: 'Rochechouart', lat: 45.8288, lng: 0.8476 },
  mode: 'sorties', vue: 'liste',
  f: { sorties: { types: [], dist: 'tout', quand: 'tout' }, lieux: { types: [], dist: 5 } },
  favs: []
};
var DATA = { sorties: [], lieux: [], communes: [], partenaires: [] };
var couleurLien = null;
var carte = null, couche = null, evInstall = null, limite = 60, couleurPrincipale = '#FF7420';
var QUAND = [['tout', 'Toutes dates'], ['jour', "Aujourd'hui"], ['weekend', 'Ce week-end'], ['semaine', '7 jours']];
var URL_LIEUX = 'https://g-impact.autonomus.fr/lieux/#gi-form';
var URL_SORTIE = 'https://g-impact.autonomus.fr/sorties/#gi-form';

try { var sv = JSON.parse(localStorage.getItem(LS)); if (sv) { Object.assign(etat, sv); } } catch (e) {}
if (etat.vue === 'rech') etat.vue = 'liste';
if (!etat.v) { etat.v = 2; if (etat.f && etat.f.lieux && etat.f.lieux.dist === 'pied') etat.f.lieux.dist = 5; }  // migration : lieux 0-5 km par défaut

function $(id) { return document.getElementById(id); }
function el(tag, p, kids) {
  var e = document.createElement(tag);
  for (var k in (p || {})) {
    if (k === 'class') e.className = p[k];
    else if (k === 'text') e.textContent = p[k];
    else if (k.slice(0, 2) === 'on') e.addEventListener(k.slice(2), p[k]);
    else e.setAttribute(k, p[k]);
  }
  (kids || []).forEach(function (c) { if (c != null) e.append(c); });
  return e;
}
function ico(n) { return el('i', { class: 'ti ti-' + n, 'aria-hidden': 'true' }); }
function sauver() { try { localStorage.setItem(LS, JSON.stringify(etat)); } catch (e) {} }
function pad(n) { return (n < 10 ? '0' : '') + n; }
function iso(d) { return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()); }
function jourDe(s) { var p = s.split('-'); return new Date(+p[0], +p[1] - 1, +p[2]); }
function norm(s) { return s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase(); }
function pluriel(n, a, b) { return n + ' ' + (n > 1 ? b : a); }

// ---------- distances ----------
function hav(a, b, c, d) {
  var r = Math.PI / 180, x = (c - a) * r, y = (d - b) * r;
  var s = Math.sin(x / 2) * Math.sin(x / 2) + Math.cos(a * r) * Math.cos(c * r) * Math.sin(y / 2) * Math.sin(y / 2);
  return 2 * 6371 * Math.asin(Math.sqrt(s));
}
// marche = vol d'oiseau x 1,2 ; voiture = km par la route estimés (vol d'oiseau x 1,3)
function mesure(it) {
  var km = hav(etat.commune.lat, etat.commune.lng, it.lat, it.lng);
  return { marche: Math.round(km * 1000 * 1.2), voiture: Math.round(km * 1.3 * 10) / 10 };
}
function dansRayon(m, dist) {
  var k = m.voiture;
  if (dist === 'pied') return m.marche <= 500;
  if (dist === 5) return k <= 5;
  if (dist === 10) return k > 5 && k <= 10;
  if (dist === 20) return k > 10 && k <= 20;
  if (dist === 30) return k > 20 && k <= 30;
  return k <= 30;
}
function pastille(m, dist) {
  return dist === 'pied'
    ? el('span', { class: 'pill' }, [ico('walk'), el('b', { text: String(Math.max(10, Math.round(m.marche / 10) * 10)) }), ' m'])
    : el('span', { class: 'pill' }, [ico('car'), el('b', { text: m.voiture < 1 ? '<1' : String(Math.round(m.voiture)) }), ' km']);
}

// ---------- résultats ----------
// ---------- offices partenaires : mise à la une signalée « Partenaire », couleur du territoire ----------
function partenaireActif() {
  var best = null, bd = 1e9;
  DATA.partenaires.forEach(function (p) {
    if (p.actif === false) return;
    var k = hav(etat.commune.lat, etat.commune.lng, p.lat, p.lng);
    if (k <= (p.rayon || 30) && k < bd) { best = p; bd = k; }
  });
  return best;
}
function estPartenaire(it, p) { return !!(p && it.source && norm(it.source).indexOf(norm(p.source)) >= 0); }
function hexRgb(h) { h = h.replace('#', ''); return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16)]; }
function melange(h, avec, t) {
  var a = hexRgb(h);
  return '#' + a.map(function (v) { var x = Math.round(v + (avec - v) * t); return (x < 16 ? '0' : '') + x.toString(16); }).join('');
}
function appliquerTheme(hex) {
  var r = document.documentElement.style, ok = hex && /^#?[0-9a-fA-F]{6}$/.test(hex);
  ['--orange', '--orange2', '--orange-txt', '--sur-orange'].forEach(function (v) { r.removeProperty(v); });
  couleurPrincipale = '#FF7420';
  if (!ok) return;
  hex = '#' + hex.replace('#', '');
  var c = hexRgb(hex), lum = (0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]) / 255;
  couleurPrincipale = hex;
  r.setProperty('--orange', hex); r.setProperty('--orange2', melange(hex, 255, 0.35));
  r.setProperty('--orange-txt', lum > 0.55 ? melange(hex, 0, 0.45) : hex);
  r.setProperty('--sur-orange', lum > 0.55 ? '#1F1F1F' : '#FFFFFF');
}
function bornes(q) {
  var d = new Date(), today = iso(d), w = d.getDay();
  function plus(n) { var e = new Date(d); e.setDate(e.getDate() + n); return iso(e); }
  if (q === 'jour') return [today, today];
  if (q === 'semaine') return [today, plus(6)];
  if (w === 0) return [today, today];
  if (w === 6) return [today, plus(1)];
  return [plus(6 - w), plus(7 - w)];
}
// recherche ciblée : sur les sorties OU sur les lieux selon l'onglet ; tous les mots doivent se retrouver ; la distance ne limite plus
function motsRecherche() { return norm($('q').value.trim()).split(/\s+/).filter(Boolean); }
function texteRecherche(mode, it) {
  if (mode === 'sorties') var g = TYPES.sorties.filter(function (x) { return x[0] === it.genre; })[0];
    return norm([it.titre, it.commune, it.lieu, it.texte, g ? g[1] : ''].join(' '));
  var ty = TYPES.lieux.filter(function (x) { return x[0] === it.type; })[0];
  return norm([it.nom, it.commune, it.texte, ty ? ty[1] : ''].join(' '));
}
function resultats() {
  var mode = etat.mode, f = etat.f[mode], today = iso(new Date()), mots = motsRecherche();
  var src = (mode === 'sorties' ? DATA.sorties : DATA.lieux).map(function (it) { return { it: it, m: mesure(it) }; });
  src = src.filter(function (x) {
    if (mode === 'sorties' && x.it.fin < today) return false;
    var t = mode === 'sorties' ? x.it.genre : x.it.type;
    if (f.types.length && f.types.indexOf(t) < 0) return false;
    if (mode === 'sorties' && f.gratuit && !/gratuit|entr[ée]e libre|participation libre/i.test((x.it.titre || '') + ' ' + (x.it.texte || ''))) return false;
    if (mode === 'sorties' && !mots.length && f.quand && f.quand !== 'tout') { var b = bornes(f.quand); if (x.it.debut > b[1] || x.it.fin < b[0]) return false; }
    if (mots.length) { var tx = texteRecherche(mode, x.it); return mots.every(function (w) { return tx.indexOf(w) >= 0; }); }
    return dansRayon(x.m, f.dist);
  });
  var part = mode === 'sorties' ? partenaireActif() : null;
  src.sort(function (a, b) {
    if (part) { var pa = estPartenaire(a.it, part) ? 0 : 1, pb = estPartenaire(b.it, part) ? 0 : 1; if (pa !== pb) return pa - pb; }
    if (mode === 'sorties' && a.it.debut !== b.it.debut) return a.it.debut < b.it.debut ? -1 : 1;
    return a.m.voiture - b.m.voiture;
  });
  return src;
}
function favorites() {
  var today = iso(new Date());
  return DATA.sorties.filter(function (s) { return etat.favs.indexOf(s.id) >= 0 && s.fin >= today; })
    .map(function (it) { return { it: it, m: mesure(it) }; })
    .sort(function (a, b) { return a.it.debut < b.it.debut ? -1 : 1; });
}
function phraseDist(f) {
  if (f.dist === 'pied') return 'à moins de 500 m à pied';
  if (f.dist === 'tout') return 'à moins de 30 km en voiture';
  var l = ''; DISTS.forEach(function (d) { if (d[0] === f.dist) l = d[1]; });
  return 'à ' + l + ' en voiture';
}

function statut(l) {
  if (!l.h) return null;
  var n = new Date(), hm = pad(n.getHours()) + ':' + pad(n.getMinutes());
  var ouvert = l.h[0].indexOf(n.getDay()) >= 0 && hm >= l.h[1] && hm < l.h[2];
  var p = l.h[2].split(':');
  var fin = +p[0] + ' h' + (p[1] !== '00' ? ' ' + p[1] : '');
  return { ouvert: ouvert, txt: ouvert ? "Ouvert jusqu'à " + fin : 'Fermé' };
}

// ---------- contrôles (pastilles + règle) ----------
function pastilleType(t, f, onclick) {
  return el('button', { class: 'chip', 'aria-pressed': String(f.types.indexOf(t[0]) >= 0), onclick: onclick }, [el('span', { class: 'pt', style: 'background:' + t[3] }), t[1]]);
}
function toggleType(code) {
  var f = etat.f[etat.mode], i = f.types.indexOf(code);
  if (i >= 0) f.types.splice(i, 1); else f.types.push(code);
  rafraichir();
}
function choisirDist(v) { etat.f[etat.mode].dist = v; rafraichir(); }

function regle() {
  var f = etat.f[etat.mode], idx = 0, RG = DISTS.filter(function (d) { return d[0] !== 'tout'; });
  RG.forEach(function (d, i) { if (d[0] === f.dist) idx = i; });
  var r = el('div', { class: 'ruler', style: '--n:' + idx }, [el('span', { class: 'fill' })]);
  RG.forEach(function (d, i) {
    r.append(el('button', {
      class: 'stop' + (i < idx ? ' pass' : '') + (i === idx ? ' on' : ''),
      'aria-pressed': String(i === idx),
      'aria-label': 'Distance ' + (i === 0 ? d[1] + ' à pied' : d[1] + ' en voiture'),
      onclick: function () { choisirDist(d[0]); }
    }, [el('span', { class: 'dot' }), el('span', { text: d[1] })]));
  });
  return el('div', {}, [r, el('div', { class: 'mode-labels' }, [el('span', { text: 'à pied' }), el('span', { text: 'en voiture' })])]);
}
function controles() {
  var box = $('controls'), f = etat.f[etat.mode];
  box.replaceChildren();
  var chips = el('div', { class: 'chips' });
  TYPES[etat.mode].forEach(function (t) { chips.append(pastilleType(t, f, function () { toggleType(t[0]); })); });
  if (etat.mode === 'sorties') {
    var q = el('div', { class: 'chips quand', role: 'group', 'aria-label': 'Quand' });
    QUAND.forEach(function (x) {
      q.append(el('button', { class: 'chip mini', 'aria-pressed': String((f.quand || 'tout') === x[0]), onclick: function () { f.quand = x[0]; rafraichir(); } }, [x[1]]));
    });
    q.append(el('button', { class: 'chip mini', 'aria-pressed': String(!!f.gratuit), title: 'Sorties dont le texte indique « gratuit » ou « entrée libre »', onclick: function () { f.gratuit = !f.gratuit; rafraichir(); } }, ['Gratuit']));
    box.append(q);
  }
  box.append(chips, regle());
}

// ---------- menu ----------
function ouvrirMenu() {
  var d = $('dlg-menu');
  function aller(txt, icone, fn) { return el('button', { onclick: function () { d.close(); fn(); } }, [ico(icone), txt]); }
  function lien(txt, icone, href) { return el('a', { href: href, target: '_blank', rel: 'noopener' }, [ico(icone), txt]); }
  function vers(mode, vue) { $('q').value = ''; etat.mode = mode; etat.vue = vue; rafraichir(); }
  var liste = el('div', { class: 'menu-liste' }, [
    aller('Les sorties', 'calendar-event', function () { vers('sorties', 'liste'); }),
    aller('Les lieux', 'map-pin', function () { vers('lieux', 'liste'); }),
    aller('La carte', 'map-2', function () { etat.vue = 'carte'; rafraichir(); }),
    aller('Mes sorties gardées', 'heart', function () { etat.vue = 'mes'; rafraichir(); }),
    aller('Changer de commune', 'home-search', ouvrirCommune),
    lien('Proposer une sortie', 'circle-plus', URL_SORTIE),
    lien('Proposer un lieu ou une association', 'circle-plus', URL_LIEUX),
    lien('Le site Ğ-impact', 'world', 'https://g-impact.autonomus.fr/')
  ]);
  if (evInstall) liste.append(aller("Installer l'app", 'download', function () { $('btn-install').click(); }));
  d.replaceChildren(el('h3', { text: 'Menu' }), liste,
    el('p', { class: 'small', text: 'Sources : particuliers du site Ğ-impact, offices de tourisme, OpenAgenda et DATAtourisme (Licence Ouverte 2.0).' }),
    el('button', { class: 'lien', text: 'Fermer', onclick: function () { d.close(); } }));
  d.showModal();
}

// ---------- liste ----------
function ligneSortie(x, premier) {
  var s = x.it, today = iso(new Date()), j = jourDe(s.debut < today ? today : s.debut);
  var f = etat.f.sorties;
  return el('button', { class: 'row' + (premier ? ' prochain' : ''), onclick: function () { ouvrirFiche('sortie', s.id); } }, [
    el('div', { class: 'date' }, [el('b', { text: String(j.getDate()) }), el('span', { text: j.toLocaleDateString('fr-FR', { month: 'short' }) })]),
    el('div', { class: 't' }, [
      el('div', { class: 'titre', text: s.titre }),
      estPartenaire(s, partenaireActif()) ? el('span', { class: 'badge', text: 'Partenaire' }) : null,
      el('div', { class: 'small', text: s.commune + ' · ' + j.toLocaleDateString('fr-FR', { weekday: 'short' }) + (s.heure ? ' · ' + s.heure.replace(':', ' h ').replace(/ h 00$/, ' h') : '') })
    ]),
    etat.favs.indexOf(s.id) >= 0 ? el('i', { class: 'ti ti-heart-filled', style: 'color:var(--orange);font-size:18px', 'aria-label': 'Gardée' }) : null,
    pastille(x.m, etat.vue === 'mes' || motsRecherche().length ? 'voiture' : f.dist)
  ]);
}
function ligneLieu(x) {
  var l = x.it, st = statut(l), type = TYPES.lieux.filter(function (t) { return t[0] === l.type; })[0];
  return el('button', { class: 'row', onclick: function () { ouvrirFiche('lieu', l.id); } }, [
    el('div', { class: 'ic' + (st && !st.ouvert ? ' ferme' : ''), style: 'color:' + type[3] }, [ico(type[2])]),
    el('div', { class: 't' }, [
      el('div', { class: 'titre', text: l.nom }),
      el('div', { class: 'small', text: type[1].replace(/s$/, '') + (st ? ' · ' + st.txt : ' · ' + l.commune) + (l.ex ? ' · exemple' : '') })
    ]),
    pastille(x.m, motsRecherche().length ? 'voiture' : etat.f.lieux.dist)
  ]);
}
function dessinerListe() {
  var box = $('liste'), res, mode = etat.mode;
  box.replaceChildren();
  if (etat.vue === 'mes') {
    res = favorites();
    $('compteur').textContent = pluriel(res.length, 'sortie gardée', 'sorties gardées');
    if (res.length) box.append(el('button', { class: 'btn sec plus', onclick: function () { telechargerIcs(res.map(function (x) { return x.it; })); } }, [ico('calendar-plus'), ' Tout ajouter à mon agenda (' + res.length + ')']));
    res.forEach(function (x, i) { box.append(ligneSortie(x, i === 0)); });
    if (!res.length) box.append(el('p', { class: 'vide', text: 'Touchez le cœur dans une sortie pour la retrouver ici.' }));
    return res;
  }
  res = resultats();
  var rech = motsRecherche().length, nom = mode === 'sorties' ? ['sortie', 'sorties'] : ['lieu', 'lieux'];
  $('compteur').textContent = pluriel(res.length, nom[0], nom[1]) + (rech ? (mode === 'sorties' ? ' trouvée' : ' trouvé') + (res.length > 1 ? 's' : '') + ' (toute la région)' : ' ' + phraseDist(etat.f[mode]));
  res.slice(0, limite).forEach(function (x, i) { box.append(mode === 'sorties' ? ligneSortie(x, i === 0 && !rech) : ligneLieu(x)); });
  if (res.length > limite) box.append(el('button', { class: 'btn sec plus', text: 'Voir plus (' + (res.length - limite) + ' restants)', onclick: function () { limite += 60; rafraichir(true); } }));
  if (!res.length) {
    box.append(el('p', { class: 'vide', text: rech ? 'Aucun résultat. Essayez un autre mot ou une autre orthographe.' : 'Rien ici avec ces réglages.' }));
    var fl = etat.f[mode];
    if (!rech && fl.dist !== 'tout') box.append(el('button', { class: 'btn sec plus', text: 'Élargir à 30 km', onclick: function () { fl.dist = 'tout'; rafraichir(); } }));
    if (!rech && fl.types.length) box.append(el('button', { class: 'btn sec plus', text: 'Retirer les filtres de type', onclick: function () { fl.types = []; rafraichir(); } }));
  }
  box.append(el('a', { class: 'ajout', href: mode === 'lieux' ? URL_LIEUX : URL_SORTIE, target: '_blank', rel: 'noopener' }, [ico('circle-plus'), mode === 'lieux' ? 'Une association ou un lieu manque ? Proposez-le (relu avant publication)' : 'Une sortie manque ? Proposez-la (relue avant publication)']));
  return res;
}

// ---------- carte ----------
function popCommune(c) {
  if (c.pop != null) return c.pop;
  var t = DATA.communes.filter(function (x) { return x[0] === c.nom && (!c.dep || x[3] === c.dep); })[0];
  return t && t[4] ? t[4] : 0;
}
function dessinerCarte(res) {
  var c = etat.commune, mode = etat.mode, kind = mode === 'sorties' ? 'sortie' : 'lieu';
  if (!window.L) { $('carte').textContent = 'Carte indisponible hors connexion.'; return; }
  if (!carte) {
    carte = L.map($('carte'), { dragging: !L.Browser.mobile });
    $('carte').setAttribute('aria-label', 'Carte des résultats');
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom: 18, attribution: '© OpenStreetMap' }).addTo(carte);
    couche = L.layerGroup().addTo(carte);
    var PleinEcran = L.Control.extend({
      options: { position: 'topright' },
      onAdd: function () {
        var b = el('button', { class: 'plein-btn', type: 'button', 'aria-label': 'Carte en plein écran', title: 'Plein écran' }, [ico('arrows-maximize')]);
        L.DomEvent.disableClickPropagation(b);
        b.addEventListener('click', function () {
          var on = $('cartebox').classList.toggle('plein');
          b.replaceChildren(ico(on ? 'arrows-minimize' : 'arrows-maximize'));
          b.setAttribute('aria-label', on ? 'Quitter le plein écran' : 'Carte en plein écran');
          if (L.Browser.mobile) { if (on) carte.dragging.enable(); else carte.dragging.disable(); }
          setTimeout(function () { carte.invalidateSize(); }, 50);
        });
        return b;
      }
    });
    new PleinEcran().addTo(carte);
  }
  couche.clearLayers();
  var lg = TYPES[mode].map(function (t) {
    return el('span', { class: 'leg' }, [el('span', { class: 'pt', style: 'background:' + t[3] }), t[1]]);
  });
  if (L.Browser.mobile) lg.push(el('span', { class: 'small astuce', text: 'Deux doigts pour déplacer la carte, un doigt pour faire défiler la page.' }));
  $('legende').replaceChildren.apply($('legende'), lg);
  var pts = [[c.lat, c.lng]];
  L.circleMarker([c.lat, c.lng], { radius: 8, color: couleurPrincipale, weight: 3, fillColor: '#FFFFFF', fillOpacity: 1 })
    .bindPopup('Vous êtes ici : ' + c.nom).addTo(couche);
  var groupes = {}, ordre = [];
  res.slice(0, 400).forEach(function (x) {
    var k = x.it.lat.toFixed(4) + ',' + x.it.lng.toFixed(4);
    if (!groupes[k]) { groupes[k] = []; ordre.push(k); }
    groupes[k].push(x);
  });
  ordre.forEach(function (k) {
    var g = groupes[k], p0 = g[0].it, code = mode === 'sorties' ? p0.genre : p0.type;
    var pop = el('div', {}, g.slice(0, 6).map(function (x) {
      var t = x.it.titre || x.it.nom;
      return el('a', { class: 'pop-l', href: '#', text: t, onclick: function (e) { e.preventDefault(); ouvrirFiche(kind, x.it.id); } });
    }));
    if (g.length > 6) pop.append(el('span', { class: 'small', text: '+ ' + (g.length - 6) + ' autres au même endroit' }));
    L.circleMarker([p0.lat, p0.lng], { radius: 10, color: '#FFFFFF', weight: 3, fillColor: couleur(mode, code), fillOpacity: 1, bubblingMouseEvents: false })
      .bindPopup(pop).addTo(couche);
    pts.push([p0.lat, p0.lng]);
  });
  setTimeout(function () {
    carte.invalidateSize();
    // centré sur la commune, zoom selon la distance ; en recherche, on cadre les résultats
    var d = etat.f[mode].dist, zoom = d === 'pied' ? 15 : d === 5 ? 12 : d === 10 ? 11 : 10, pop = popCommune(c);
    zoom = Math.max(9, zoom - (pop >= 80000 ? 2 : pop >= 20000 ? 1 : 0));  // grande ville : plan plus large
    if (motsRecherche().length && pts.length > 1) carte.fitBounds(pts, { padding: [30, 30], maxZoom: 14 });
    else carte.setView([c.lat, c.lng], zoom);
  }, 0);
}

// ---------- fiche ----------
var CRLF = String.fromCharCode(13, 10);
function evenementIcs(it) {
  function jour(s) { return s.replace(/-/g, ''); }
  var fin = jourDe(it.fin > it.debut ? it.fin : it.debut); fin.setDate(fin.getDate() + 1);
  var BS = String.fromCharCode(92);
  function esc(t) { return String(t || '').split(BS).join(BS + BS).split(',').join(BS + ',').split(';').join(BS + ';').split(String.fromCharCode(10)).join(BS + 'n'); }
  return ['BEGIN:VEVENT', 'UID:' + it.id + '@g-impact.autonomus.fr',
    'DTSTAMP:' + new Date().toISOString().replace(/[-:]/g, '').slice(0, 15) + 'Z', 'DTSTART;VALUE=DATE:' + jour(it.debut), 'DTEND;VALUE=DATE:' + jour(iso(fin)),
    'SUMMARY:' + esc(it.titre), 'LOCATION:' + esc((it.lieu ? it.lieu + ', ' : '') + it.commune),
    'DESCRIPTION:' + esc((it.heure ? 'Heure : ' + it.heure + '. ' : '') + (it.lien || '')), 'END:VEVENT'].join(CRLF);
}
function telechargerIcs(liste) {
  var txt = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//G-impact Sorties//FR'].concat([].concat(liste).map(evenementIcs), ['END:VCALENDAR']).join(CRLF);
  var a = el('a', { href: URL.createObjectURL(new Blob([txt], { type: 'text/calendar' })), download: 'sorties-g-impact.ics' });
  document.body.append(a); a.click(); a.remove();
}
function ligneFiche(icone, txt) { return el('div', { class: 'ligne' }, [ico(icone), el('span', { text: txt })]); }
function ouvrirFiche(kind, id) {
  var d = $('dlg-fiche'), it, m;
  d.replaceChildren();
  d.className = 'sheet fiche';
  if (kind === 'sortie') {
    it = DATA.sorties.filter(function (s) { return s.id === id; })[0]; m = mesure(it);
    var today = iso(new Date()), j = jourDe(it.debut < today ? today : it.debut), garde = etat.favs.indexOf(id) >= 0;
    d.append(
      el('button', { class: 'coeur', 'aria-pressed': String(garde), 'aria-label': garde ? 'Retirer des sorties gardées' : 'Garder cette sortie', onclick: function () {
        var i = etat.favs.indexOf(id); if (i >= 0) etat.favs.splice(i, 1); else etat.favs.push(id);
        rafraichir(); ouvrirFiche(kind, id);
      } }, [ico(garde ? 'heart-filled' : 'heart')]),
      el('div', { class: 'gros', text: String(j.getDate()) }),
      el('div', { class: 'small', text: j.toLocaleDateString('fr-FR', { weekday: 'long', month: 'long' }) + (it.heure ? ', ' + it.heure.replace(':', ' h ').replace(/ h 00$/, ' h') : '') }),
      el('h3', { text: it.titre, style: 'margin-top:10px' }),
      ligneFiche('map-pin', (it.lieu ? it.lieu + ', ' : '') + it.commune),
      ligneFiche('car', 'À ' + Math.round(m.voiture) + ' km en voiture' + (m.marche <= 500 ? ', ' + m.marche + ' m à pied' : '')),
      it.fin > it.debut ? ligneFiche('calendar', "Jusqu'au " + jourDe(it.fin).toLocaleDateString('fr-FR', { day: 'numeric', month: 'long' })) : null,
      it.texte ? el('p', { text: it.texte, style: 'color:var(--texte2)' }) : null,
      estPartenaire(it, partenaireActif()) ? el('p', { class: 'small' }, [el('span', { class: 'badge', text: 'Partenaire' }), ' ' + partenaireActif().nom + ' : mise en avant sur son territoire']) : null,
      it.source ? el('p', { class: 'small', text: it.source.indexOf('DATAtourisme') === 0 ? 'Source : ' + it.source.replace('DATAtourisme · ', '') + ', via DATAtourisme (Licence Ouverte 2.0)' : 'Source : ' + it.source }) : null,
      it.lien ? el('a', { class: 'lien', text: 'En savoir plus', href: it.lien, target: '_blank', rel: 'noopener', style: 'margin:0 0 4px;color:var(--orange)' }) : null,
      el('a', { class: 'btn', text: 'Itinéraire', target: '_blank', rel: 'noopener',
        href: 'https://www.google.com/maps/dir/?api=1&destination=' + it.lat + ',' + it.lng }),
      el('div', { class: 'actions' }, [
        el('button', { class: 'btn sec', onclick: function () { telechargerIcs(it); } }, [ico('calendar-plus'), ' Mon agenda']),
        navigator.share ? el('button', { class: 'btn sec', onclick: function () { navigator.share({ title: it.titre, text: it.titre + ' · ' + it.commune, url: it.lien || location.href.split('?')[0] }).catch(function () {}); } }, [ico('share'), ' Partager']) : null
      ])
    );
  } else {
    it = DATA.lieux.filter(function (l) { return l.id === id; })[0]; m = mesure(it);
    var st = statut(it), type = TYPES.lieux.filter(function (t) { return t[0] === it.type; })[0];
    d.append(
      el('div', { class: 'ic', style: 'width:56px;height:56px;font-size:30px;color:' + type[3] }, [ico(type[2])]),
      el('h3', { text: it.nom, style: 'margin-top:12px' }),
      el('div', { class: 'small', text: type[1].replace(/s$/, '') }),
      ligneFiche('map-pin', it.commune),
      ligneFiche('walk', m.marche <= 500 ? m.marche + ' m à pied' : 'À ' + Math.round(m.voiture) + ' km en voiture'),
      st ? ligneFiche('clock', st.txt) : null,
      it.texte ? el('p', { text: it.texte, style: 'color:var(--texte2)' }) : null,
      it.lien ? el('a', { class: 'lien', text: 'Site web', href: it.lien, target: '_blank', rel: 'noopener', style: 'margin:0 0 4px;color:var(--orange)' }) : null,
      it.src === 'osm' ? el('p', { class: 'small', text: 'Source : © contributeurs OpenStreetMap (ODbL)' }) : null,
      it.src === 'dt' ? el('p', { class: 'small', text: 'Source : ' + (it.par || 'office de tourisme') + ', via DATAtourisme (Licence Ouverte 2.0)' }) : null,
      el('a', { class: 'btn', text: 'Itinéraire', target: '_blank', rel: 'noopener',
        href: 'https://www.google.com/maps/dir/?api=1&destination=' + it.lat + ',' + it.lng })
    );
  }
  d.append(el('button', { class: 'lien', text: 'Fermer', onclick: function () { d.close(); } }));
  Array.prototype.slice.call(d.childNodes).forEach(function (n) { if (n.nodeType === 3 && n.textContent === 'null') n.remove(); });  // append(null) écrit « null »
  if (!d.open) d.showModal();
}

// ---------- commune ----------
function choisirCommune(c) { etat.commune = c; $('q').value = ''; $('dlg-commune').close(); rafraichir(); }
function nomCommune(c) { return c.nom + (c.dep ? ' (' + c.dep + ')' : ''); }
function ouvrirCommune() {
  var d = $('dlg-commune'), sug = el('div', { class: 'suggestions', hidden: '' }), msg = el('p', { class: 'small' });
  var champ = el('input', { class: 'champ', type: 'text', placeholder: 'Bordeaux, Poitiers, Rochechouart…', autocomplete: 'off', 'aria-label': 'Nom de la commune' });
  function prendre(c) { choisirCommune({ nom: c[0], lat: c[1], lng: c[2], dep: c[3], pop: c[4] || 0 }); }
  champ.addEventListener('input', function () {
    var q = norm(champ.value.trim());
    sug.replaceChildren();
    if (q.length < 2) { sug.hidden = true; return; }
    var deb = [], ctn = [];
    DATA.communes.forEach(function (c) { var n = norm(c[0]); if (n.indexOf(q) === 0) deb.push(c); else if (n.indexOf(q) > 0) ctn.push(c); });
    function proche(a, b) { return hav(etat.commune.lat, etat.commune.lng, a[1], a[2]) - hav(etat.commune.lat, etat.commune.lng, b[1], b[2]); }
    deb.sort(proche); ctn.sort(proche);
    deb.concat(ctn).slice(0, 10).forEach(function (c) {
      sug.append(el('button', { onclick: function () { prendre(c); } }, [c[0], el('span', { class: 'dep', text: '(' + c[3] + ')' })]));
    });
    sug.hidden = !sug.children.length;
  });
  d.replaceChildren(el('h3', { text: 'Votre commune' }), el('p', { class: 'small', text: 'Toute la Nouvelle-Aquitaine. Le numéro du département est entre parenthèses.' }), champ, sug);
  if (navigator.geolocation) {
    d.append(el('button', { class: 'btn sec', text: 'Utiliser ma position', onclick: function () {
      msg.textContent = 'Recherche de votre position…';
      navigator.geolocation.getCurrentPosition(function (p) {
        var lat = p.coords.latitude, lng = p.coords.longitude, best = null, bd = 1e9;
        DATA.communes.forEach(function (c) { var k = hav(lat, lng, c[1], c[2]); if (k < bd) { bd = k; best = c; } });
        choisirCommune({ nom: best && bd < 8 ? best[0] : 'Ma position', dep: best && bd < 8 ? best[3] : '', lat: lat, lng: lng });
      }, function (err) {
        var c = err && err.code;
        msg.textContent = c === 1 ? "Autorisation refusée. Touchez le cadenas à côté de l'adresse, choisissez « Position » puis « Autoriser », et réessayez. Ou saisissez votre commune."
          : c === 3 ? 'Le téléphone met trop de temps à vous localiser. Réessayez dehors ou saisissez votre commune.'
          : "Votre appareil n'a pas donné sa position (localisation désactivée ?). Activez la localisation dans les réglages ou saisissez votre commune.";
      }, { timeout: 20000, maximumAge: 600000, enableHighAccuracy: false });
    } }));
  }
  d.append(msg, el('button', { class: 'lien', text: 'Fermer', onclick: function () { d.close(); } }));
  d.showModal();
}

// ---------- affichage général ----------
function rafraichir(keep) {
  if (keep !== true) limite = 60;
  sauver();
  document.body.dataset.vue = etat.vue;
  $('commune-nom').textContent = nomCommune(etat.commune);
  $('q').placeholder = etat.mode === 'sorties' ? 'Rechercher une sortie…' : 'Rechercher un lieu…';
  Array.prototype.forEach.call($('seg').children, function (b) {
    var on = b.dataset.mode === etat.mode;
    b.classList.toggle('on', on); b.setAttribute('aria-selected', String(on));
  });
  Array.prototype.forEach.call(document.querySelectorAll('.nav button'), function (b) { b.classList.toggle('on', b.dataset.view === etat.vue); });
  controles();
  var pa = partenaireActif();
  appliquerTheme(couleurLien || (pa && pa.couleur));
  var res = dessinerListe();
  if (pa && etat.vue !== 'mes' && etat.mode === 'sorties' && res.some(function (x) { return estPartenaire(x.it, pa); }))
    $('liste').prepend(el('p', { class: 'une', text: 'À la une : ' + pa.nom + ' (partenaire)' }));
  $('exemple').hidden = !res.some(function (x) { return x.it.ex; });
  $('rech').hidden = etat.vue === 'mes';
  $('liste').hidden = etat.vue === 'carte';
  $('cartebox').hidden = etat.vue !== 'carte';
  if (etat.vue !== 'carte') $('cartebox').classList.remove('plein');
  if (etat.vue === 'carte') dessinerCarte(res);
}

// ---------- lien d'un office : ?c=commune&d=distance&o=nom de l'office&emb=1 (voir outils/lien-office.html) ----------
function appliquerLien() {
  var p = new URLSearchParams(location.search), c = p.get('c'), d = p.get('d'), o = p.get('o');
  if (c) {
    var n = norm(c), dp = p.get('dep'), t = DATA.communes.filter(function (x) { return norm(x[0]) === n && (!dp || x[3] === dp); })[0];
    if (t) { etat.commune = { nom: t[0], lat: t[1], lng: t[2], dep: t[3], pop: t[4] || 0 }; etat.mode = 'sorties'; etat.vue = 'liste'; }
  }
  if (d !== null) {
    var ok = DISTS.filter(function (x) { return String(x[0]) === d; })[0];
    if (ok) etat.f.sorties.dist = ok[0];
  }
  if (p.get('couleur') && /^#?[0-9a-fA-F]{6}$/.test(p.get('couleur'))) couleurLien = p.get('couleur');
  if (o) $('seg').before(el('p', { class: 'partenaire', text: 'Agenda proposé avec ' + o.slice(0, 60) }));
  if (p.get('emb') === '1') document.body.classList.add('emb');
}

// ---------- démarrage ----------
Array.prototype.forEach.call($('seg').children, function (b) { b.addEventListener('click', function () { etat.mode = b.dataset.mode; $('q').value = ''; rafraichir(); }); });
Array.prototype.forEach.call(document.querySelectorAll('.nav button'), function (b) { b.addEventListener('click', function () { etat.vue = b.dataset.view; rafraichir(); }); });
$('q').addEventListener('input', function () { rafraichir(); });
$('btn-menu').addEventListener('click', ouvrirMenu);
$('btn-commune').addEventListener('click', ouvrirCommune);
Array.prototype.forEach.call(document.querySelectorAll('dialog'), function (d) {
  d.addEventListener('click', function (e) { if (e.target === d) d.close(); });
});

window.addEventListener('beforeinstallprompt', function (e) { e.preventDefault(); evInstall = e; $('btn-install').hidden = false; });
$('btn-install').addEventListener('click', function () {
  if (!evInstall) return;
  evInstall.prompt();
  evInstall.userChoice.then(function () { evInstall = null; $('btn-install').hidden = true; });
});
if (/iphone|ipad/i.test(navigator.userAgent) && !navigator.standalone && !localStorage.getItem('gi-ios')) {
  var tip = el('p', { class: 'ios', text: 'Pour installer : touchez Partager, puis « Sur l\'écran d\'accueil ». (Toucher pour fermer)',
    onclick: function () { tip.remove(); try { localStorage.setItem('gi-ios', '1'); } catch (e) {} } });
  $('seg').before(tip);
}
if ('serviceWorker' in navigator && location.protocol !== 'file:') navigator.serviceWorker.register('sw.js');

var API_SORTIES = 'https://g-impact.autonomus.fr/wp-json/gi/v1/app';
function json(u) { return fetch(u, { cache: 'no-cache' }).then(function (r) { return r.json(); }); }
// les sorties viennent du site (particuliers) ET des offices de tourisme (data/offices.json, mis à jour chaque nuit) ;
// data/sorties.json sert de secours hors connexion pour les sorties du site
function chargerSorties() { return json(API_SORTIES).then(function (d) { if (!d.sorties) throw 0; return d; }).catch(function () { return json('data/sorties.json'); }); }
// mise à jour de nuit : GitHub (workflow maj-nuit.yml) publie offices.json ; l'app prend le plus récent entre cette copie et celle de l'hébergement
var URL_OFFICES = 'https://annaintelligencemedia.github.io/gimpact-sorties/data/offices.json';  // publié chaque nuit par le workflow GitHub maj-nuit.yml
function chargerOffices() {
  var lire = function (u) { return json(u).then(function (d) { return d && d.sorties ? d : null; }).catch(function () { return null; }); };
  return Promise.all([lire('data/offices.json'), URL_OFFICES ? lire(URL_OFFICES) : null]).then(function (r) {
    var a = r[0], b = r[1], d = a;
    if (b && (!a || ((b.meta || {}).maj || '') > ((a.meta || {}).maj || ''))) d = b;
    return d ? d.sorties : [];
  });
}
Promise.all([chargerSorties(), chargerOffices(), json('data/lieux.json'), json('data/communes.json'), json('data/partenaires.json').catch(function () { return { partenaires: [] }; })]).then(function (r) {
  var vus = {};
  DATA.sorties = r[0].sorties.concat(r[1]).filter(function (s) { if (vus[s.id]) return false; vus[s.id] = 1; return true; });
  DATA.sorties.forEach(function (x) { x.genre = GI_CLASSER.sortie(x); });  // une seule règle de classement pour toutes les sources
  DATA.lieux = r[2].lieux; DATA.lieux.forEach(function (x) { x.type = GI_CLASSER.lieu(x); });
  DATA.communes = r[3]; DATA.partenaires = (r[4] && r[4].partenaires) || [];
  appliquerLien();
    rafraichir();
}).catch(function () {
  $('commune-nom').textContent = nomCommune(etat.commune);
  $('liste').replaceChildren(el('p', { class: 'vide', text: 'Impossible de charger les données. Vérifiez votre connexion.' }));
});
})();
