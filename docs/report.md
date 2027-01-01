# Virtual Queue API : rapport de projet DevOps

**Réalisé par :** Mayssa Abdouli et Fatma Bouajla  
**Établissement :** École Nationale d'Ingénieurs de Carthage (ENICarthage)  
**Formation :** Génie informatique  
**Année universitaire :** 2026 – 2027  
**Dépôt :** [github.com/AbdouliM/virtual-queue-api](https://github.com/AbdouliM/virtual-queue-api)

## Introduction

Une API qui fonctionne sur un seul PC ne suffit pas. Il faut pouvoir la tester à chaque modification, la lancer
partout de la même façon, vérifier sa sécurité et savoir ce qui se passe quand elle tourne.

Ce projet applique ces idées à un service simple : une file d'attente virtuelle. Le service est court,
et l'essentiel du travail porte sur la chaîne DevOps : gestion du travail sur GitHub, conteneurs, pipeline CI/CD,
observabilité, sécurité et Kubernetes.

## 1. Le service

L'API Virtual Queue remplace la borne à tickets d'une clinique, d'une banque ou d'une administration.
Un visiteur prend un ticket et suit sa position. Un agent appelle le visiteur suivant.
Il y a trois files séparées : `general`, `payment` et `information`.

| Méthode et route | Rôle |
|---|---|
| `POST /queues/{service}/tickets` | Prendre un ticket |
| `GET /tickets/{ticket_id}` | Lire son statut et sa position |
| `DELETE /tickets/{ticket_id}` | Annuler un ticket en attente |
| `GET /queues/{service}` | Voir le nombre de personnes en attente et le dernier numéro appelé |
| `POST /queues/{service}/next` | Appeler le ticket suivant |
| `GET /healthz` | Vérifier que l'API répond |
| `GET /metrics` | Lire les métriques |

Un ticket a trois statuts possibles : `waiting`, `called` ou `cancelled`. L'API répond avec des codes HTTP clairs :

- **404** : le ticket n'existe pas, ou personne n'attend ;
- **409** : le ticket est déjà appelé ou annulé, donc on ne peut plus l'annuler ;
- **422** : le service demandé n'existe pas.

Le code de l'API tient dans `app/main.py` (92 lignes). L'observabilité est séparée dans `app/observability.py` (67 lignes).
Les tickets sont gardés en mémoire.

**Deux agents peuvent-ils appeler le même ticket ?** Non. L'API traite les demandes l'une après l'autre,
donc chaque agent reçoit un ticket différent.

## 2. Architecture et choix des outils

```mermaid
%%{init: {'theme': 'neutral'}}%%
flowchart LR
    user[Visiteur ou agent] --> api[API]
    prometheus[Prometheus] -- lit /metrics --> api
    api -- envoie les traces --> tempo[Tempo]
    grafana[Grafana] --> prometheus
    grafana --> tempo
```

*Figure 1 : architecture du service et des outils d'observabilité*

| Besoin | Outil | Pourquoi |
|---|---|---|
| API | FastAPI | Peu de code, et la page de documentation est générée |
| Conteneur | Docker, Docker Compose | Une seule commande lance l'API et ses outils |
| CI/CD | GitHub Actions | Tourne à côté du code et des pull requests |
| Métriques et dashboard | Prometheus, Grafana | Prometheus garde les mesures, et Grafana les affiche |
| Tracing | OpenTelemetry, Tempo | Les traces sont visibles dans Grafana, comme les métriques |
| Scans de sécurité | Semgrep, OWASP ZAP | L'un lit le code, l'autre teste l'API en marche |
| Kubernetes | kind | Un cluster qui tourne sur un PC et dans le pipeline |

## 3. Travail sur GitHub

Le projet est découpé en quatre issues. Chaque issue a sa branche et sa pull request, et la pull request ferme l'issue.
La branche `main` est protégée : le code des quatre phases est passé par une pull request, approuvée par l'autre
membre du binôme.

| Issue | Pull request | Réalisée par | Relue par |
|---|---|---|---|
| [#1](https://github.com/AbdouliM/virtual-queue-api/issues/1) API et tests | [#5](https://github.com/AbdouliM/virtual-queue-api/pull/5) | Mayssa | Fatma |
| [#2](https://github.com/AbdouliM/virtual-queue-api/issues/2) Docker et pipeline | [#6](https://github.com/AbdouliM/virtual-queue-api/pull/6) | Fatma | Mayssa |
| [#3](https://github.com/AbdouliM/virtual-queue-api/issues/3) Observabilité | [#7](https://github.com/AbdouliM/virtual-queue-api/pull/7) | Mayssa | Fatma |
| [#4](https://github.com/AbdouliM/virtual-queue-api/issues/4) Kubernetes et documentation | [#8](https://github.com/AbdouliM/virtual-queue-api/pull/8) | Fatma | Mayssa |

Les relectures ont posé des questions sur les choix techniques. Par exemple :

- **Pourquoi créer un utilisateur dans le conteneur ?** Par défaut, un conteneur tourne en root. Avec un utilisateur
  simple, une faille dans l'API donne moins de droits à un attaquant.
- **Pourquoi utiliser la route et non la vraie URL dans les métriques ?** Chaque ticket a un identifiant différent.
  Avec la vraie URL, il y aurait une métrique par ticket.
- **Pourquoi une seule copie de l'API ?** Les tickets sont en mémoire. Avec deux copies, chacune aurait sa propre file.

Les messages de commit commencent par un type (`feat`, `test`, `ci`, `docs`), ce qui rend l'historique facile à lire.

## 4. Conteneurs

Le **Dockerfile** part de l'image légère `python:3.12-slim`. Il applique quatre règles :

- les dépendances sont installées avant de copier le code, donc Docker les garde en cache quand seul le code change ;
- seul le dossier `app` est copié dans l'image ;
- l'API tourne avec un utilisateur simple, et non en root ;
- un contrôle de santé appelle `/healthz` toutes les 10 secondes.

**Docker Compose** lance quatre services avec une seule commande : l'API, Prometheus, Tempo et Grafana.
Les pages web de ces outils sont ouvertes seulement sur le PC (`127.0.0.1`), et non sur le réseau.

## 5. Pipeline CI/CD

Chaque pull request lance les quatre premières étapes. Un merge sur `main` les relance, puis publie l'image.

| Étape | Ce qu'elle fait | Elle attend |
|---|---|---|
| 1. Tests | pytest lance les 11 tests | – |
| 2. Build | Construit l'image, démarre l'API et prend un ticket | Tests |
| 3. SAST | Semgrep lit le code et le Dockerfile | – |
| 4. Déploiement et DAST | Déploie l'API dans un cluster Kubernetes temporaire, puis la scanne avec ZAP | Tests, SAST |
| 5. Publication | Envoie l'image sur GitHub Container Registry | Build, déploiement |

Un échec bloque les étapes qui en dépendent : une image dont les tests échouent n'est jamais publiée.
Le pipeline complet dure environ 3 minutes (figure 2).

Les 11 tests vérifient l'ordre d'appel, l'annulation, les erreurs, les métriques et les logs.

**Pourquoi un cluster temporaire ?** GitHub ne peut pas accéder à un cluster sur un PC. Le pipeline crée donc son propre
cluster, qui disparaît à la fin. Le cluster local utilise l'image publiée et les mêmes fichiers Kubernetes.

L'image publiée est publique : `ghcr.io/abdoulim/virtual-queue-api:latest`.

## 6. Observabilité

Les trois signaux répondent à trois questions différentes :

| Signal | Question | Dans le projet |
|---|---|---|
| Métriques | Combien ? | `/metrics` donne le nombre de requêtes et le temps de réponse par route. Prometheus les lit toutes les 5 secondes |
| Logs | Que s'est-il passé ? | Une ligne JSON par requête, et le détail de l'erreur si l'API échoue |
| Traces | Combien de temps a duré cette requête ? | Une trace par requête, envoyée à Tempo avec OpenTelemetry |

Exemple de log :

```json
{"time": "2027-01-01T19:14:16Z", "level": "INFO", "method": "POST",
 "route": "/queues/{service}/tickets", "status": 201, "duration_ms": 1.2,
 "trace_id": "8ad21e773b85bf135a499acdf6a036b4"}
```

Le champ `trace_id` relie les logs aux traces : on copie l'identifiant dans Grafana et on retrouve la requête (figure 5).

Le **dashboard** Grafana affiche le taux de succès, les requêtes par seconde, les requêtes par statut et le temps de
réponse p95, c'est-à-dire le temps sous lequel passent 95 % des requêtes (figure 4).
Il est chargé automatiquement au démarrage.

Les routes `/healthz` et `/metrics` ne sont pas comptées : elles sont appelées par des outils, et non par des utilisateurs.

## 7. Sécurité

| Scan | Outil | Résultat |
|---|---|---|
| SAST | Semgrep, 158 règles sur 12 fichiers | 0 problème trouvé |
| DAST | OWASP ZAP, sur l'API déployée dans Kubernetes | 118 contrôles réussis, 2 avertissements, 0 échec |

**SAST.** Semgrep lit le code sans le lancer. Un problème trouvé arrête le pipeline.

**DAST.** ZAP lit la documentation OpenAPI de l'API, puis envoie des requêtes à chaque route. Ses avertissements
n'arrêtent pas le pipeline : le rapport est gardé avec chaque exécution pour être lu.

Les deux avertissements sont des en-têtes HTTP absents : `X-Content-Type-Options` et `Cross-Origin-Resource-Policy`.
Ils protègent les pages web dans un navigateur. Le risque est faible ici, car l'API renvoie du JSON.

Le projet applique aussi ces protections :

- les entrées sont vérifiées : un service inconnu ou un identifiant mal écrit est refusé ;
- le conteneur ne tourne pas en root ;
- le pipeline n'a que des droits de lecture, sauf l'étape qui publie l'image ;
- aucun mot de passe n'est écrit dans le dépôt.

Un scan sans problème ne prouve pas que l'API est sans faille : il montre que ces outils n'ont rien trouvé.

## 8. Kubernetes

- Un **Deployment** décrit l'API à lancer. Si le pod disparaît, Kubernetes en crée un nouveau (figure 11).
- Un **Service** donne à l'API une adresse fixe dans le cluster, même si le pod change.
- La **readiness probe** vérifie que l'API est prête avant de lui envoyer des requêtes.
- La **liveness probe** redémarre le conteneur si l'API ne répond plus.
- Les **ressources** sont définies : l'API demande 64 Mo de mémoire et ne peut pas dépasser 256 Mo.

Il y a une seule copie, car les tickets sont en mémoire et deux copies ne les partageraient pas.

## 9. Limites et améliorations possibles

| Limite | Amélioration |
|---|---|
| Les tickets sont perdus quand l'API s'arrête, et une seule copie peut tourner | Ajouter une base de données |
| Toute personne qui accède à l'API peut appeler le ticket suivant | Ajouter une connexion pour les agents |
| L'image publiée a seulement le tag `latest` | Ajouter un tag par commit, pour savoir quelle version tourne |
| Deux en-têtes HTTP sont absents | Les ajouter à chaque réponse |
| Prometheus, Tempo et Grafana tournent avec Docker Compose | Les déployer aussi dans Kubernetes |

## 10. Leçons apprises

- **Le premier commit est important.** Notre dépôt a été créé vide : `main` n'existait pas et la première pull request
  ne pouvait pas être ouverte. Nous avons créé `main`, puis replacé notre branche dessus.
- **Les petites pull requests sont plus faciles à relire.** Une pull request par phase a donné des questions et des
  réponses claires.
- **Un test réussi ne suffit pas.** Le pipeline démarre aussi le conteneur et le déploie, ce qui vérifie le Dockerfile
  et les fichiers Kubernetes.
- **Un choix simple a des conséquences.** Garder les tickets en mémoire rend le code court, mais limite Kubernetes
  à une seule copie.

## Conclusion

Chaque modification du service est testée, scannée et déployée automatiquement dans un cluster temporaire, puis l'image
est publiée après le merge. Son fonctionnement est visible dans un dashboard, des logs et des traces.

Ce projet nous a montré que le code n'est qu'une partie du travail : la façon de le relire, de le livrer et de le
surveiller compte autant. La première amélioration serait une base de données, pour garder les tickets et lancer
plusieurs copies de l'API.

## Annexe : captures et résultats

### Pipeline CI/CD

![Pipeline CI/CD](evidence/pipeline-ci.png)

*Figure 2 : toutes les étapes réussissent sur `main`, des tests à la publication de l'image*

### Résultat SAST

```text
Scan completed successfully.
  Findings: 0 (0 blocking)
  Rules run: 158
  Targets scanned: 12
  Parsed lines: ~100.0%
Ran 158 rules on 12 files: 0 findings.
```

### Résultat DAST

![Rapport OWASP ZAP](evidence/zap-report.png)

*Figure 3 : rapport OWASP ZAP, sans alerte haute ou moyenne*

### Dashboard

![Dashboard Grafana](evidence/grafana-dashboard.png)

*Figure 4 : taux de succès, trafic, statuts et temps de réponse dans Grafana*

### Trace

![Trace dans Grafana](evidence/tempo-trace.png)

*Figure 5 : une requête retrouvée avec l'identifiant présent dans les logs*

### Logs JSON

![Logs JSON](evidence/logs-json.png)

*Figure 6 : une ligne par requête, avec sa route, son statut, sa durée et son identifiant de trace*

### Page des métriques

![Page des métriques](evidence/metrics.png)

*Figure 7 : nombre de requêtes par route et par statut*

### Cible Prometheus

![Cible Prometheus](evidence/prometheus-target.png)

*Figure 8 : Prometheus lit les métriques de l'API (état : UP)*

### Pod et service Kubernetes

![Pod et service Kubernetes](evidence/kubernetes.png)

*Figure 9 : l'API tourne dans un pod, derrière un service*

### API dans Kubernetes

![API dans Kubernetes](evidence/kubernetes-api.png)

*Figure 10 : l'API du cluster, ouverte sur le port 8020*

### Redémarrage automatique

![Redémarrage automatique](evidence/kubernetes-restart.png)

*Figure 11 : le pod est supprimé, et Kubernetes en démarre un nouveau*
