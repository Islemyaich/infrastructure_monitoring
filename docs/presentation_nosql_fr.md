# InfraPulse — Surveillance intelligente des conteneurs

**Présentation pour le cours NoSQL**  
Étudiant(e) : … · Professeur : … · Date : …

---

## Diapositive 1 — Une panne qui pose une question

### « Pourquoi notre application est-elle devenue lente ? »

Imaginez que plusieurs services tournent dans des conteneurs Docker. Un matin, l’application répond très lentement. Un conteneur consomme peut-être trop de mémoire, le CPU est peut-être saturé, ou un service s’est arrêté.

L’équipe ouvre les outils et voit les valeurs **à cet instant**. Mais une question reste : **qu’est-ce qui s’est passé avant la panne ?**

**À dire :** Je commence par une situation concrète. On sait qu’il y a un problème, mais sans suivi il est difficile d’en trouver la cause : une capture instantanée ne raconte pas l’évolution.

---

## Diapositive 2 — Le problème devient un besoin

Pour comprendre et prévenir ce type d’incident, il faut pouvoir :

- surveiller l’état et les ressources de chaque conteneur ;
- repérer les seuils anormaux et prévenir l’équipe ;
- conserver des mesures dans le temps pour voir les tendances ;
- comparer les conteneurs et consulter leurs logs.

**À dire :** Le défi n’est donc pas seulement d’afficher un chiffre. Il faut collecter régulièrement les mesures, garder un historique consultable et transformer les dépassements en alertes utiles.

---

## Diapositive 3 — La réponse : InfraPulse

### Une plateforme de supervision des conteneurs Docker

InfraPulse collecte les mesures CPU, mémoire et réseau, suit l’état des conteneurs et affiche les résultats dans un tableau de bord.

Quand une condition dépasse un seuil pendant la durée prévue, le backend crée ou actualise une alerte. Les mesures conservées permettent ensuite d’afficher des courbes et de comparer la consommation sur une heure, 24 heures ou 7 jours.

Depuis l’interface, on peut aussi consulter les logs et démarrer, arrêter ou redémarrer un conteneur.

**À dire :** Dans notre histoire, InfraPulse donne à l’équipe les indices qui manquaient : ce qui se passe maintenant, ce qui s’est passé avant, et quel service demande de l’attention.

---

## Diapositive 4 — Comment les composants collaborent

```text
Docker Engine ── métriques / état ──► Backend FastAPI
                                          │       │
                              écrit / lit │       │ API REST
                                          ▼       ▼
                                      MongoDB   Frontend React / Vite
                                    historique       ▲
                                    + alertes        │ affichage / actions
                                                    └───────────────
```

- **Docker Engine** fournit l’état, les statistiques et les logs des conteneurs.
- **Backend FastAPI** interroge Docker, détecte les alertes, lit/écrit dans MongoDB et expose les routes API.
- **MongoDB** conserve les mesures historiques et les documents d’alerte.
- **Frontend React / Vite** demande les données au backend et affiche le tableau de bord, les alertes et les analyses.

**À dire :** Suivons une mesure : Docker la fournit, le backend la traite, MongoDB la conserve, puis le frontend la demande à l’API pour l’afficher. Les actions de l’utilisateur passent aussi par l’API vers le backend et Docker.

---

## Diapositive 5 — La question du stockage

Le backend reçoit deux types de données qui évoluent :

1. **Des mesures répétées dans le temps** : CPU, mémoire, réseau, statut et date de collecte.
2. **Des événements d’alerte** : conteneur concerné, métrique, seuil, sévérité et état actif/résolu.

Il faut donc stocker de nombreux points horodatés et pouvoir retrouver rapidement les alertes selon plusieurs critères.

**À dire :** C’est ici que le sujet NoSQL entre dans notre projet. Une fois l’architecture comprise, on peut regarder pourquoi MongoDB convient à ces données et comment le code l’utilise.

---

## Diapositive 6 — Le rôle de NoSQL : MongoDB

InfraPulse utilise MongoDB, une base NoSQL orientée documents. Les données sont conservées en documents BSON, avec une structure proche de JSON.

Deux collections principales sont utilisées :

- **`metric_history`** : collection time series pour les échantillons horodatés ;
- **`alerts`** : documents représentant les alertes actives ou résolues.

**Pourquoi ce choix ?** Une mesure constitue un document autonome, et une alerte rassemble naturellement les informations de son événement. MongoDB fournit aussi les index et les agrégations nécessaires aux recherches et aux classements.

**À dire :** NoSQL intervient dans la persistance et l’interrogation. FastAPI garde la responsabilité de la collecte et des règles métier ; MongoDB conserve les données et aide à les retrouver et les analyser.

---

## Diapositive 7 — Exemple de document de métrique

```json
{
  "captured_at": "2026-12-04T10:15:00Z",
  "container": { "id": "abc123", "name": "server-1" },
  "status": "running",
  "cpu_percent": 23.7,
  "memory_usage_bytes": 73400320,
  "memory_percent": 41.2,
  "network_rx_bytes": 38120,
  "network_tx_bytes": 21950
}
```

- `captured_at` situe l’échantillon dans le temps.
- `container` regroupe l’identité et le nom associés à la mesure.
- Les champs décrivent un instantané : un document par conteneur et par collecte enregistrée.
- Les échantillons sont enregistrés toutes les **60 secondes** et conservés **30 jours** par défaut.

**À dire :** Ce sont les valeurs par défaut du code et elles sont configurables. La collecte live tourne séparément, toutes les 10 secondes par défaut.

---

## Diapositive 8 — Pourquoi une collection time series ?

- Les mesures ont une structure commune : date, conteneur, statut et valeurs numériques.
- MongoDB utilise `captured_at` comme champ temporel et `container` comme métadonnée.
- La rétention automatique supprime les mesures expirées après la durée configurée.
- Les requêtes filtrent par conteneur et période pour alimenter les courbes.
- Les agrégations calculent moyennes, pics et nombres d’échantillons.

**À dire :** Le modèle time series convient à des observations successives et évite de gérer manuellement l’effacement des anciens points. Les mesures antérieures au démarrage de la collecte ne sont pas reconstituées.

---

## Diapositive 9 — Alertes : documents et règles

Une alerte MongoDB contient notamment :

- le conteneur et le type d’événement ;
- la sévérité (`warning` ou `critical`) ;
- la métrique, la valeur courante et le seuil ;
- le statut (`active` ou `resolved`) ;
- les dates de première détection, dernière mise à jour et résolution.

Le backend détecte notamment une utilisation CPU ou mémoire élevée et un conteneur arrêté. Il crée ou met à jour l’alerte, puis la résout quand la condition revient à la normale.

**À dire :** Les seuils par défaut sont CPU 80 %/95 % et mémoire 85 %/95 % pour les niveaux warning/critical. Les seuils et durées sont configurables. MongoDB conserve l’état courant et l’historique des alertes.

---

## Diapositive 10 — Requêtes, index et résultats

- Recherche de mesures par identifiant de conteneur et intervalle de dates.
- Classement des conteneurs selon CPU, mémoire ou trafic réseau.
- Agrégation MongoDB avec `$match`, `$group`, `$avg`, `$max` et `$sort` pour les classements numériques.
- Index sur les alertes pour accélérer les filtres par statut, date, conteneur, sévérité et type.
- Index unique partiel : une seule alerte **active** du même type peut exister pour un conteneur.

**Résultat visible :** courbes CPU/mémoire, alertes actives et résolues, comparaisons des ressources et suivi du trafic.

**À dire :** Le trafic réseau est un compteur cumulatif Docker. Le classement calcule ses variations entre échantillons et tient compte d’une remise à zéro lors d’un redémarrage.

---

## Diapositive 11 — Bilan et limites

### Apport de NoSQL dans InfraPulse

- Un modèle document qui représente les mesures et les alertes.
- Une collection time series avec rétention des anciennes mesures.
- Des index adaptés aux lectures fréquentes et à la cohérence des alertes actives.
- Des agrégations qui produisent les statistiques du tableau de bord.

### Points à garder en tête

- L’historique dépend de la disponibilité de Docker, du backend et de MongoDB.
- La rétention est limitée à 30 jours par défaut ; les données antérieures ne sont pas rétroalimentées.
- MongoDB ne remplace pas la logique métier : FastAPI calcule les règles d’alerte et prépare les réponses de l’API.

**Conclusion à dire :** Nous sommes partis d’une panne difficile à expliquer faute d’historique. InfraPulse collecte les données et les transforme en alertes et analyses. MongoDB joue un rôle central pour conserver et interroger les mesures temporelles et les événements, tandis que FastAPI orchestre la logique de surveillance.

---

## Questions possibles du professeur

**Pourquoi MongoDB plutôt qu’une base relationnelle ?**  
Le projet manipule des séries de mesures et des documents d’alerte, avec des lectures par période, des agrégations et une rétention temporelle. MongoDB propose directement des collections time series et permet un modèle document lisible. Une base relationnelle pourrait aussi convenir ; le choix dépend des besoins et du contexte.

**Est-ce que MongoDB est sans schéma ?**  
Le schéma est flexible, mais les documents du projet suivent une structure définie dans le code et validée côté API avec Pydantic. « Flexible » ne veut donc pas dire « sans organisation ».

**À quoi servent les index ?**  
Ils réduisent le travail nécessaire pour retrouver des alertes selon les champs filtrés. L’index unique partiel assure aussi une règle métier : une seule alerte active par conteneur et type.

**Qu’est-ce que l’agrégation ?**  
C’est un pipeline MongoDB qui filtre les documents, les regroupe et calcule des résultats comme une moyenne ou un maximum.

**Que se passe-t-il si MongoDB est indisponible ?**  
Le backend signale un état de santé dégradé et réessaie d’initialiser ses dépendances. La persistance et l’historique ne peuvent pas fonctionner tant que MongoDB n’est pas disponible.
