# Lire et corriger une activité enregistrée

## Courbe FC seconde par seconde

- `get_activity_fit_messages(activity_id, message_types=["record"], include_records=true,
  message_limit=1000, message_offset=N)` : ~1,8 Mo de JSON par page de 1000 records, déversé
  en spillover. Parser les fichiers spillover avec un script, jamais via `read_file`.
- `message_limit=5000` a échoué (`SSE stream ended without a response`) : rester à 1000.
- Champs d'un record : `timestamp` (UTC), `heart_rate`, `distance`. Ajouter le décalage
  horaire local avant de raisonner en heures.
- `get_activity_exercise_sets` sur une séance non structurée renvoie un seul set
  `UNKNOWN` : inutile pour découper.

## Activité oubliée (non arrêtée à temps)

- Aucun outil MCP ne rogne ni ne supprime une activité ; le type `strength_training` est
  `trimmable: false` côté Garmin.
- Seul repli : `create_manual_activity(type_key, date, duration_minutes, start_time,
  activity_name, time_zone="Europe/Paris")` puis l'athlète supprime l'originale dans
  l'appli. L'activité manuelle n'a **pas de courbe FC** : reporter FC moy/max de la vraie
  fenêtre dans la description (`set_activity_description`).
- Le dire avant d'agir : tant que l'originale n'est pas supprimée, la séance compte deux
  fois. Vérifier ensuite avec `get_activities_by_date` — une activité manuelle a déjà
  disparu de la liste alors que l'originale y restait.
