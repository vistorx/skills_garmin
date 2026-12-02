# Flux bruts d'une activité (FC seconde par seconde)

À charger quand le résumé d'activité ne suffit pas : activité oubliée en marche à couper,
séance à découper en phases, vérification d'une exécution réelle minute par minute.

## Procédure

1. **Identifier l'activité** : `get_activities_by_date(jour, jour)` → `id`, `start_time`,
   `duration_seconds`. Une durée anormale (2 h+ pour une séance d'1 h) confirme l'oubli.
2. **Ne pas compter sur les marqueurs de séance.** Sur une activité renfo non découpée,
   `get_activity_exercise_sets` renvoie souvent un seul set `UNKNOWN` couvrant toute la
   durée : aucun repère exploitable. Passer directement au flux brut.
3. **Ne pas compter sur la FC journalière.** `get_heart_rates(date)` n'est à jour que
   jusqu'à la dernière synchro complète de la journée (souvent le matin) : elle peut ne pas
   couvrir l'activité du jour. Le FIT de l'activité, lui, est complet.
4. **Récupérer le flux `record`** :
   `get_activity_fit_messages(activity_id, message_types=["record"], include_records=true,
   message_limit=1000, message_offset=N)`, en suivant `pagination.next_offset` jusqu'à son
   absence.
   - **1000 par page, pas 5000** : un record pèse ~1,9 Ko en JSON (une page de 1000 ≈
     1,8 Mo) ; à 5000 la réponse dépasse ce que le transport tient et le flux se coupe sans
     résultat.
   - Chaque page part en spillover sur disque : **ne jamais la relire avec `read_file`**,
     la parser en Python depuis les fichiers spill (chemins donnés dans la réponse) et
     agréger en une fois.
   - Champs utiles par record : `timestamp`, `heart_rate` (`distance` à 0 en renfo).
5. **Convertir l'heure** : les `timestamp` FIT sont en **UTC**. Ajouter le décalage local
   avant de raisonner en heures de séance, sinon la coupe tombe une heure à côté.
6. **Agréger** par minute (ou 5 min pour un survol), puis tracer la FC lissée 30 s avec la
   coupe proposée (matplotlib, voir `medical-report/references/load-symptom-chart.md` pour
   l'environnement graphique).

## Lire le tracé pour trouver la vraie fin

- Profil type d'une séance kiné / renfo : pic d'échauffement (vélo) → bouffées courtes
  et répétées (les séries) → retour durable vers la FC de repos. **La fin = la fin de la
  dernière bouffée suivie de ce retour au calme.**
- **Examiner ce qui suit la coupe avant de le jeter.** Si la FC remonte au-dessus du
  niveau de la séance (trajet à vélo, escaliers, autre sport), c'est une activité réelle :
  demander ce que c'était — elle mérite peut-être sa propre activité plutôt qu'une
  suppression. Supposer « assis au bureau » sans regarder fausse la charge dans l'autre
  sens.
- Donner les chiffres des deux segments (durée, FC moy, FC max) : c'est ce qui permet à
  l'athlète de valider la coupe.

## Corriger l'activité

Aucun outil MCP actuel ne recoupe une activité. Proposer les deux options et laisser
choisir :

| Option | Garde la courbe FC | Charge d'entraînement |
|---|---|---|
| Noter la vraie fenêtre + stats dans `set_activity_description` | oui | reste gonflée |
| `create_manual_activity` à la bonne durée, puis l'athlète supprime l'originale dans l'app | non | correcte |

Ne jamais créer l'activité manuelle sans accord : tant que l'originale existe, la charge
est comptée deux fois.
