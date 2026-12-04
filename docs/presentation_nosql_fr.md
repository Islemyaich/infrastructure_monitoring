# Infrastructure Monitoring — Une histoire de données avec NoSQL

**Support de présentation — cours NoSQL**  
Présenté par : … · Professeur : … · Date : …

---

## Diapositive 1 — Le problème : une infrastructure qui ralentit

Imaginez qu’un service web réponde soudainement avec lenteur. Plusieurs ressources sont surveillées : serveurs, conteneurs ou autres composants. L’équipe remarque un ralentissement, mais elle ne sait pas immédiatement quelle ressource est en cause, ni quand le problème a commencé.

Une seule mesure prise à l’instant présent ne suffit pas à expliquer l’incident. Il faut retrouver les mesures précédentes et les événements associés.

**À dire :** Notre histoire commence par une question opérationnelle : « Que s’est-il passé avant que le service ralentisse ? » Sans historique centralisé, il est difficile de répondre.

---

## Diapositive 2 — Du problème au besoin

Pour enquêter et suivre l’état des ressources, il faut pouvoir :

- enregistrer des mesures horodatées ;
- retrouver les dernières mesures de toutes les ressources ;
- consulter l’historique d’une ressource ;
- conserver des événements et des alertes avec leur niveau de sévérité et leur état.

**À dire :** Il ne s’agit pas uniquement de stocker des chiffres : chaque observation doit être associée à une ressource et à un instant. Les alertes et événements ajoutent le contexte utile à l’analyse.

---

## Diapositive 3 — La réponse : Infrastructure Monitoring

Le dépôt fournit une API de monitoring construite avec **FastAPI**. Elle permet d’envoyer des mesures, puis de les lire par ressource ou parmi les mesures les plus récentes.

Le code définit également les modèles de données et les dépôts MongoDB pour les mesures, les événements et les alertes. Les données d’une mesure comprennent notamment l’identifiant et le nom de la ressource, les usages CPU, mémoire, disque et réseau, ainsi qu’un horodatage.

**À dire :** La solution organise la collecte et la consultation via une API. Dans l’état actuel du dépôt, l’API reçoit les mesures par requête ; la collecte automatique depuis une infrastructure et une interface graphique ne sont pas décrites comme implémentées.

---

## Diapositive 4 — Le parcours d’une mesure

```text
Client / système de collecte
          │ POST /api/metrics/
          ▼
     API FastAPI
          │ valide avec le modèle Metric
          ▼
Repository MongoDB ─────► collection "metrics"
                               │
             ┌─────────────────┴────────────────┐
             ▼                                  ▼
 GET /api/metrics/                    GET /api/metrics/{resource_id}
 mesures récentes                     historique d'une ressource
```

- **FastAPI** expose les routes HTTP.
- **Pydantic** valide et structure les données de métrique.
- **Le repository** exécute les insertions et les requêtes MongoDB.
- **MongoDB** conserve les documents dans les collections du projet.

**À dire :** Une requête POST arrive à l’API, la donnée est validée, puis le repository l’insère dans MongoDB. Les routes GET interrogent ensuite la collection pour retourner les mesures.

---

## Diapositive 5 — Où intervient NoSQL ?

Le projet utilise **MongoDB**, une base NoSQL orientée documents. Une mesure est stockée comme document BSON, dont la structure est proche de JSON.

```json
{
  "resource_id": "container_1",
  "resource_name": "nginx",
  "cpu_usage": 25.5,
  "memory_usage": 60.2,
  "disk_usage": 45.0,
  "network_rx": 1024,
  "network_tx": 2048,
  "timestamp": "2026-11-30T14:30:00Z"
}
```

**À dire :** Chaque document rassemble l’identité de la ressource et les valeurs qui décrivent une observation. MongoDB permet d’insérer et de retrouver ces objets sans répartir chaque mesure dans plusieurs tables liées.

---

## Diapositive 6 — Les collections : mesures, événements et alertes

Le code sépare les données selon leur rôle :

- **`metrics`** : mesures CPU, mémoire, disque et réseau associées à une ressource et à une date ;
- **`events`** : type et description d’un événement, ressource concernée, sévérité, date et détails facultatifs ;
- **`alerts`** : titre, message, ressource, sévérité, statut (`active`, `acknowledged`, `resolved`) et dates de création/résolution.

**À dire :** On garde des collections distinctes parce qu’une mesure, un événement et une alerte ne répondent pas aux mêmes questions. Le modèle document reste lisible et peut comporter des détails facultatifs, comme le champ `details` d’un événement.

---

## Diapositive 7 — Comment le projet interroge les documents

- Les mesures d’une ressource sont filtrées par `resource_id`, triées par `timestamp` décroissant, puis limitées en nombre.
- Les dernières mesures globales sont triées par date et limitées.
- Les événements peuvent être lus par date récente ou filtrés par sévérité.
- Les alertes peuvent être filtrées par statut et triées par date de création.

**À dire :** Les requêtes correspondent aux besoins exposés par l’API : voir les dernières données, remonter l’historique d’une ressource et filtrer les événements ou les alertes.

---

## Diapositive 8 — Pourquoi les index ?

La fonction `create_indexes()` prépare des index pour les parcours courants :

- mesures par `resource_id` et `timestamp` ;
- événements par `timestamp` ;
- événements par `severity` et `timestamp` ;
- alertes par `status` et `created_at`.

Un index aide MongoDB à retrouver les documents pertinents sans parcourir toute la collection à chaque requête.

**À dire :** Les index sont choisis à partir des filtres et tris utilisés dans le projet. Ils ont un coût de stockage et doivent être adaptés aux requêtes réellement exécutées.

---

## Diapositive 9 — Pourquoi MongoDB dans ce projet ?

- Le modèle document représente directement une mesure, un événement ou une alerte.
- Les champs optionnels et les détails variables s’intègrent naturellement à des documents structurés.
- Les lectures par ressource, date, sévérité ou statut sont exprimées par filtres MongoDB.
- Les index soutiennent les tris et filtres prévus par les repositories.

**À dire :** Ce choix convient aux besoins visibles du projet. Une base relationnelle pourrait également répondre à ces besoins ; MongoDB est ici une option cohérente avec le stockage orienté documents et les requêtes utilisées.

---

## Diapositive 10 — Conclusion : retour à la panne

Au début, l’équipe ne savait pas expliquer le ralentissement, car elle manquait d’un historique exploitable. L’API du projet permet d’enregistrer des mesures horodatées et de les retrouver par ressource ou par date. Les événements et alertes ajoutent un contexte complémentaire.

**Conclusion à dire :** NoSQL intervient dans la persistance et la consultation des données de monitoring. FastAPI reçoit et valide les demandes, les repositories exécutent les opérations, et MongoDB stocke les documents avec des index pour les requêtes prévues. On peut ainsi revenir aux observations passées pour mieux comprendre un incident.

---

## Questions possibles du professeur

**MongoDB est-il sans schéma ?**  
Le modèle des documents est flexible, mais le projet définit des structures avec Pydantic. Flexible ne signifie donc pas désorganisé.

**Pourquoi un document pour une mesure ?**  
Cela regroupe la ressource, les valeurs observées et l’horodatage dans un même objet facile à insérer et à lire.

**À quoi sert l’index composé sur les mesures ?**  
Il correspond à la recherche par ressource et au tri chronologique. Les index doivent être confirmés par les requêtes et volumes réels.

**Le dépôt implémente-t-il une collection time series MongoDB ?**  
Dans le code actuel, les mesures sont insérées dans une collection MongoDB ordinaire `metrics`. Le projet ajoute un index composé sur la ressource et la date, mais ne déclare pas de collection native MongoDB time series.

**Le monitoring est-il collecté automatiquement ?**  
La route POST permet au client d’envoyer une mesure. La collecte automatique depuis Docker ou d’autres ressources dépendrait d’un composant client/agent qui n’apparaît pas dans l’API actuelle.
