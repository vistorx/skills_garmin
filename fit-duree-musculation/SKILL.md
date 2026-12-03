---
name: fit-duree-musculation
description: Use when a strength activity ran too long. Fix its FIT.
version: 1.3.0
author: hermes-garmin-skills contributors
license: MIT
metadata:
  hermes:
    tags: [garmin, strava, fit, strength, duration]
    related_skills: [garmin-mcp-upload, garmin-workouts]
---

# Corriger la durée d'une activité FIT de musculation

Raccourcit une activité de musculation Garmin dont la durée est fausse (montre oubliée,
repos interminable) en éditant son fichier `.fit` d'origine, pour qu'elle s'affiche juste
dans Garmin Connect et Strava. Ne touche ni aux séries, ni aux répétitions, ni aux poids, ni
aux exercices. Script en bibliothèque standard uniquement : `scripts/fit_fix_duration.py`.

## When to Use

- « J'ai oublié d'arrêter ma montre », « la séance fait 2 h au lieu de 45 min ».
- « Écourte le dernier repos à 5 min ».
- « Mets la durée totale à T » (souvent la somme d'un tableau de séries Garmin Connect :
  Durée + Repos de chaque ligne).
- Repérage proactif : une activité `strength_training` dont la durée dépasse nettement la
  séance habituelle de l'athlète mérite d'être signalée.

**Règle absolue : rien d'autre ne change.** Séries, répétitions, poids, exercices et autres
messages sont recopiés octet pour octet.

## Ce que l'agent peut faire, et ce qu'il ne peut pas faire

| Étape | Qui |
|---|---|
| Télécharger le `.fit` d'origine | **Athlète**, sauf dossier partagé (voir ci-dessous) |
| Inspecter, corriger, vérifier | Agent — script via l'outil `terminal` |
| Valider la coupe | **Athlète** — rien n'est livré sans son accord |
| Supprimer l'activité d'origine dans Garmin Connect | **Athlète** — le MCP Garmin n'a **aucun** outil de suppression d'activité |
| Importer le fichier corrigé dans Garmin Connect | **Athlète** — aucun outil d'import d'activité (web : Importer des données) |
| Supprimer l'original et importer dans Strava | **Athlète** — l'API Strava n'expose plus la suppression depuis 2017 |

Avant d'annoncer une limite, relancer `tool_search` (« garmn delete activity », « garmn
upload activity ») : si un outil apparaît, l'utiliser et mettre ce tableau à jour.

### Récupérer le fichier `.fit`

`download_activity_file` écrit le fichier **sur la machine du serveur MCP**, pas sur celle de
l'agent : l'appel répond « Activity file saved » avec un chemin qui n'existe pas côté agent.
Vérifier avec `search_files` avant de s'y fier.

- **Sans dossier partagé (cas par défaut)** : demander à l'athlète le fichier d'origine.
  Garmin Connect web → l'activité → roue dentée → *Exporter l'original* (un `.zip` contenant
  le `.fit`), puis l'envoyer dans la conversation. Décompresser avec Python (`zipfile`).
- **Avec dossier partagé** : un volume monté à la fois dans le conteneur du serveur MCP
  Garmin et dans celui de l'agent. Appeler `download_activity_file(activity_id=ID,
  format="fit")` **sans** `output_dir` : le fichier part dans le dossier par défaut du
  serveur (chemin côté serveur renvoyé dans `file_path`). Le retrouver côté agent via
  `mount | grep -i garmin` (le point de montage diffère du chemin serveur). Un `output_dir`
  pointant vers un chemin de l'agent écrit hors du partage : le fichier reste invisible.

`get_activity_fit_messages` décode le même fichier mais ne rend pas les octets bruts : il
sert à inspecter, pas à reconstruire un `.fit` à corriger.

## Pourquoi changer la durée totale ne suffit pas

Strava ignore `session.total_timer_time`. Il calcule la durée à partir de l'étendue des
messages `record` (une mesure par seconde) et de l'événement d'arrêt du chrono. Il faut donc :

1. supprimer les `record` horodatés après la nouvelle fin (début + total) ;
2. ramener l'événement timer `stop` / `stop_all` et les `device_info` postérieurs à l'heure
   de fin ;
3. recalculer la taille des données dans l'en-tête, le CRC d'en-tête et le CRC de fichier.

## Champs FIT concernés (message global / champ)

- `session` (18) : 2 = start_time, 7 = total_elapsed_time, 8 = total_timer_time (uint32, ms)
- `activity` (34) : 0 = total_timer_time (uint32, ms)
- `set` (225) : 0 = duration (uint32, ms), 3 = repetitions, 5 = set_type (0 = repos,
  1 = actif), 10 = message_index
- `record` (20), `event` (21 : champ 0 = event, 0 = timer ; champ 1 = event_type, 4 =
  stop_all, 9 = stop_disable_all), `device_info` (23), 253 = timestamp (secondes depuis
  le 31/12/1989)

## Procédure

1. **Identifier l'activité** : `get_activities_by_date` → `id`, date, heure de début,
   durée affichée.
2. **Isoler le fichier** dans un dossier dédié, hors du dossier du skill :
   `$TMPDIR/fitfix/<ID>/data/in.fit` (voir « Récupérer le fichier `.fit` »).
3. **Inspecter**, via l'outil `terminal` (Python lancé avec `-I`) :
   `python3 -I <skill_dir>/scripts/fit_fix_duration.py $TMPDIR/fitfix/<ID>/data/<ID>.fit --inspect`
   Le script liste chaque série (index, actif/repos, durée, répétitions), leur somme, la
   durée enregistrée et l'étendue des `record`. Si les séries ne correspondent pas à ce que
   décrit l'athlète (série manquante, répétitions à 0 alors qu'il dit les avoir corrigées),
   le signaler **avant** toute modification : le `.fit` d'origine ne contient pas les
   modifications faites en ligne dans Garmin Connect.
4. **Proposer la coupe à l'athlète et attendre son accord.** Donner l'ancienne et la
   nouvelle durée du repos visé, la nouvelle durée totale, et l'heure de fin qui en découle.
   Quand le fichier ne compte qu'une série (séance non découpée, cas fréquent), s'appuyer
   sur la courbe de FC (`get_activity_fit_messages`, `message_types=["record"]`,
   `include_records=true`) pour situer la vraie fin.
5. **Calculer la durée à modifier** :
   - « repos à X min » → `--rest-seconds X*60` ;
   - « total = T » → repos = T − somme des autres séries. Si le tableau de l'athlète contient
     des séries absentes du fichier, le repos absorbe leur durée : le dire ;
   - par défaut le dernier repos est modifié ; sinon `--rest-index N` (`message_index` vu à
     l'inspection) ;
   - **fichier à une seule série** (séance non découpée, fréquent en kiné) : il n'y a aucun
     repos à viser. Utiliser `--set-seconds S` (dernière série par défaut, ou
     `--set-index N`), avec S = nouvelle durée totale voulue. Exclusif de `--rest-seconds`.
6. **Corriger** :
   `python3 -I <skill_dir>/scripts/fit_fix_duration.py <in.fit> $TMPDIR/fitfix/<ID>/out/<AAAA-MM-JJ>_<nom>_corrige.fit --rest-seconds S`
   Créer `out/` avant. Le script relit le fichier produit et affiche le résultat.
7. **Vérifier** dans la sortie : somme des séries = `total_timer_time` =
   `total_elapsed_time`, étendue des records ≈ total (à 1 s près), assertion CRC passée.
8. **Livrer** le fichier en pièce jointe (`MEDIA:<chemin absolu>`) avec, en clair :
   - la date et l'heure de début de l'activité, son `id` Garmin d'origine ;
   - l'ancienne et la nouvelle durée totale, l'ancienne et la nouvelle durée du repos ;
   - le nombre de mesures supprimées après la nouvelle fin ;
   - les étapes de son côté, dans l'ordre : supprimer l'original dans Garmin Connect,
     importer le corrigé (Garmin Connect web → Importer des données), supprimer l'original
     dans Strava, importer le corrigé dans Strava. Supprimer **avant** d'importer, sinon
     Strava refuse le fichier comme doublon.
9. **Après réimport**, relire l'activité avec `get_activities_by_date` : nouvel `id`, nouvelle
   durée. Mettre à jour les notes de suivi qui citaient l'ancien `id`.

## Pièges

- **Un fichier à une seule série** : `--rest-seconds` s'arrête sur « Série de repos
  introuvable ». C'est normal : utiliser `--set-seconds` (étape 5).
- **Éditions Garmin Connect perdues au réimport** : noms d'exercices, poids, répétitions
  corrigées, durées de repos et titre modifiés en ligne ne sont **pas** dans le `.fit`
  d'origine (le fichier ne garde que les exercices auto-détectés, poids à 0). Comparer
  `--inspect` à `get_activity_exercise_sets` ; si ça diffère, lister à l'athlète ce qui
  sera perdu et obtenir son choix avant de livrer.
- **Statistiques résumées non recalculées** : FC moyenne et max, calories, temps par zone et
  charge d'entraînement restent ceux du fichier d'origine. Strava les recalcule à partir des
  mesures restantes ; Garmin Connect peut ne pas le faire.
- **Une seule session gérée** : si le fichier en contient plusieurs, s'arrêter et prévenir.
- **Pas d'ajout ni de suppression de série** : reproduire exactement un tableau Connect avec
  des séries absentes est une autre tâche (il faudrait choisir les codes d'exercice).
- **Une activité recréée à la main** (`create_manual_activity`) perd la courbe cardiaque et
  ne règle rien côté Strava : c'est le contournement à éviter, ce skill le remplace.

## Exemples validés

- Séance de 2:00:10 dont le dernier repos fait 1:24:37 : avec `--rest-seconds 300`, le repos
  passe à 5:00, le total à 40:33,8, 4 776 records supprimés.
- Séance de 3:23:20 avec une seule série active de 9:45,9 : pour un total cible de 36:25,9
  (tableau Connect : 9:45,9 + 3:34 + 18:06 + 5:00), `--rest-seconds 1600`. Le repos fait
  alors 26:40 et absorbe les lignes absentes du fichier.
- Fichier de test (2 séries actives + repos final de 100 min) : `--rest-seconds 300` donne
  un total de 27:00, 5 700 records supprimés, `stop_all` recalé ; relu sans erreur par
  `fitdecode` avec contrôle CRC activé.

## Vérification

La sortie « RÉSULTAT » du script affiche une somme des séries égale à
`session.total_timer_time`, une étendue des records égale au total à 1 s près, et le script
se termine sans `AssertionError` sur le CRC.
