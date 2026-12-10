/* Classement des sorties et des lieux par mots-clés (une seule règle pour toutes les sources).
   Sorties : Arts, Événements, Nature, Sport. Priorité : Nature > Sport > Arts ; sans mot-clé, l'ancien classement est gardé (culture = Événements).
   On regarde d'abord le titre, puis le texte. Lieux : Nature d'abord (titre ou texte), puis les autres types d'après le titre. */
(function (root) {
'use strict';

function norm(s) { return String(s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[’']/g, ' '); }

var NATURE = /\b(nature|naturel\w*|randonn\w*|balade\w*|promenade\w*|sentier\w*|foret\w*|plage\w*|marais|oiseau\w*|ornitho\w*|faune|flore|botanique|jardin\w*|riviere\w*|etang\w*|lac|cueillette\w*|champignon\w*|plante\w*|arbre\w*|verger\w*|estuaire|dune\w*|grotte\w*|bivouac|environnement\w*|ecolog\w*|biodiversite|zones? humides?|reserve naturelle)\b/;
var SPORT = /\b(sport\w*|course\w*|trail|marathon|running|cyclo\w*|velo\w*|vtt|cyclisme|natation|football|foot|rugby|basket\w*|handball|volley\w*|tennis|golf|judo|karate|boxe|escrime|fitness|gym|gymnastique|petanque|surf|voile|kayak|canoe|escalade|ski|patinoire|patinage|equitation|triathlon|tournoi|match|competition|aviron|badminton|pilates|zumba|marche nordique|athletisme|tir a l arc)\b/;
var ARTS = /\b(exposition\w*|expo|vernissage\w*|peinture\w*|peintre\w*|sculpt\w*|artiste\w*|art|arts|galerie\w*|photograph\w*|dessin\w*|illustration\w*|musee\w*|concert\w*|musique|musical\w*|chant\w*|chorale|orchestre|theatre|spectacle\w*|danse\w*|ballet|cinema|film\w*|opera|jazz|recital|calligraph\w*|ceramique|poterie|gravure|lecture\w*|conte\w*|marionnette\w*|cirque|humour|slam)\b/;

// Sortie : renvoie 'nature' | 'sport' | 'art' | 'culture' (culture = Événements)
function sortie(s) {
  var t = norm(s.titre), sets = [[NATURE, 'nature'], [SPORT, 'sport'], [ARTS, 'art']], i;
  for (i = 0; i < sets.length; i++) if (sets[i][0].test(t)) return sets[i][1];
  if (NATURE_TEXTE.test(norm(s.texte))) return 'nature';  // « nature » dans le texte : nature (seul mot-clé lu dans le texte)
  return s.genre === 'art' || s.genre === 'sport' || s.genre === 'nature' ? s.genre : 'culture';
}

var NATURE_TEXTE = /\b(nature|randonn\w*|sentier\w*|foret\w*|plage\w*|marais|oiseau\w*|faune|flore)\b/;
var LIEUX = [
  ['caritatif', /\b(secours populaire|secours catholique|secours islamique|emmaus|restos du c\w*|banque alimentaire|croix rouge|epicerie solidaire|vestiaire)\b/],
  ['recyclerie', /\b(recyclerie\w*|ressourcerie\w*|repair cafe|friperie\w*|depot vente)\b/],
  ['tierslieu', /\b(tiers lieu\w*|mediatheque\w*|bibliotheque\w*|fab ?lab|coworking)\b/],
  ['artistique', /\b(musee\w*|galerie\w*|theatre|cinema|atelier d art|centre d art|artistes?)\b/],
  ['monument', /\b(chateau\w*|abbaye\w*|eglise\w*|chapelle\w*|cathedrale\w*|prieure\w*|donjon\w*|manoir\w*|dolmen\w*|menhir\w*|ruines?|remparts?|couvent\w*|phare|moulin\w*)\b/]
];
function lieu(l) {
  var n = norm(l.nom);
  if (NATURE.test(n) || NATURE_TEXTE.test(norm(l.texte))) return 'nature';
  for (var i = 0; i < LIEUX.length; i++) if (LIEUX[i][1].test(n)) return LIEUX[i][0];
  return l.type;
}

root.GI_CLASSER = { sortie: sortie, lieu: lieu };
if (typeof module !== 'undefined') module.exports = root.GI_CLASSER;
})(typeof window !== 'undefined' ? window : globalThis);
