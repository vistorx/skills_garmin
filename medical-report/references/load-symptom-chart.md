# Graphique charge / symptômes

Croiser les symptômes d'une zone blessée avec le volume d'impact et l'intensité des
activités. Sert à montrer **quelle variable déclenche la douleur** — la donnée qu'un
praticien n'a pas et que seul le journal Garmin conserve.

## Procédure

1. **Activités** : `get_activities_by_date(start_date, end_date)` sur toute la période
   blessure (6 à 12 semaines), tous sports. Garder `date`, `type`, `steps`, `avg_hr_bpm`,
   `duration_seconds`.
2. **Symptômes** : relire `plans/` (journal de suivi), le profil `injuries`, puis
   `session_search(query="genou douleur")` (adapter la zone) pour récupérer les retours
   passés jamais chiffrés. Dater chaque point avec la date de l'événement, pas celle du
   message.
3. **Traduire en échelle 0–10** : 0 rien · 1 gêne · 2–3 douleur légère / persistante ·
   4–5 douleur nette · 6+ douleur vive qui arrête la séance. Chaque point porte
   `measured: true` seulement si l'athlète a donné le chiffre lui-même.
4. **Écrire le JSON** (format en tête de `scripts/impact_symptom_chart.py`) puis lancer le
   script via `terminal`. Sortie dans `plans/` du profil, livrée avec `MEDIA:<chemin>`.
5. **Contrôler l'image** avec `vision_analyze` (chevauchements d'annotations, légende sur
   les données) et corriger avant envoi.

Prérequis : matplotlib. S'il manque, créer un venv dans le scratch du profil :
`python3 -m venv chartenv && chartenv/bin/pip install -q matplotlib`, puis lancer le
script avec `chartenv/bin/python`.

## Volume d'impact : modèle

Impacts = pas enregistrés × facteur de charge, normalisé sur un appui de course
(~2,5 × poids du corps) :

| Sport | Facteur | Raison |
|---|---|---|
| course | 1,0 | référence |
| basket / sports de pivot | 1,5 | réceptions de sauts et changements d'appui |
| escalade, renfo | 0,5 | les pas sont de la marche entre deux essais ou exercices |
| marche | 0,5 | ~1,2 × poids du corps |

- Une activité sans compteur de pas (multisport notamment) : estimer depuis la distance
  courue, ~1 250 pas/km en footing lent, et le signaler en note de bas de graphique.
- Toujours écrire en note ce que le modèle **ne mesure pas** : réceptions de bloc,
  drop-knee, pliométrie.

## Lecture à livrer

Cinq constats chiffrés au maximum, dans cet ordre :

1. Le pic de symptômes coïncide-t-il avec le pic du cumul 7 jours ?
2. L'intensité prédit-elle quelque chose ? Comparer la séance douloureuse à une séance
   plus intense restée indolore : si la douloureuse est la plus calme, c'est le volume.
3. Le sport hors course qui pèse le plus.
4. Les périodes où les symptômes **ne suivent plus** la charge (stables ou en hausse sans
   impacts) : orienter vers une cause hors entraînement.
5. Où se situe la séance la plus récente par rapport aux pics.

Puis une ligne sur la limite des données (combien de points chiffrés vs reconstruits) et
la règle de progression qui en découle, exprimée en impacts.
