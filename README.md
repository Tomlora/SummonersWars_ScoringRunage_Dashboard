# Summoners War · Scoring & Runage

Tableau de bord Streamlit pour analyser un export SW Exporter, identifier les runes à améliorer et suivre l’historique du compte.

## Démarrage local

Python **3.12**, pandas **3.0.1**, Streamlit **1.65.0**.

```sh
python -m venv .venv
# Windows : .venv\Scripts\activate
# Linux/macOS : source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run server.py
```

Sans `API_SQL`, les imports et les analyses fonctionnent en mémoire. **Explorer la démo** ouvre un compte fictif équipé, construit à partir de `examples/demo.json`. La démo et son fichier téléchargeable restent hors sauvegarde, même lorsqu’une base est configurée. Un nouvel import réussi remplace les données de la session. Un échec conserve l’analyse précédente.

Pour essayer le planificateur, ouvrez **Trouver un build** depuis la vue générale. La démo donne +212 SPD avec les runes seules. Choisissez **Lyra** pour inclure sa vitesse de base et le bonus Swift. Elle atteint 337 SPD, ou 340 avec trois jets maximaux. Le [guide de planification](docs/accounts-and-planning.md#priorités-et-simulations) décrit les objectifs, le stock et le suivi des tâches.

## Historique et déploiement

Sur le PC Windows qui héberge le site, utiliser `run.bat` pour démarrer le tunnel Cloudflare et Streamlit. Si le tunnel fonctionne déjà, lancer uniquement la commande Streamlit ci-dessus depuis le dossier du projet. `server.py` filtre les chemins HTTP incompatibles avec Windows avant la recherche de fichiers et charge `scoring_runage.py`. Un lancement direct de ce dernier contourne le filtre.

La configuration `.streamlit/config.toml` du projet active les protections CORS et XSRF et autorise `https://scoringsw.eu`. Pour un autre domaine, adapter `server.corsAllowedOrigins` et `client.allowedOrigins`. Le lanceur laisse intacte la configuration globale du compte Windows.

`API_SQL` contient l’URL SQLAlchemy PostgreSQL de l’installation existante. Le schéma utilisé est `sw`. Ne pas mettre les identifiants dans Git. Les tables historiques et les référentiels `sw_ref_monsters`, `sw_ref_monsters_stats` et `sw_where2use` doivent déjà exister : ce dépôt ne contient pas un installateur de base complet.

1. Sauvegarder la base existante et tester la migration sur sa copie.
2. Appliquer `migrations/20261005_import_manifest.sql` dans cette copie, puis dans l’environnement cible validé.
3. Installer les dépendances dans un environnement Python 3.12 neuf et exécuter les tests.
4. Redémarrer Streamlit ; importer un compte de test, vérifier les scores, les exports et les historiques.

Le rôle applicatif doit pouvoir lire/écrire les tables du schéma. La création automatique du manifeste est conservée pour les installations disposant du droit `CREATE`. La migration préalable évite de dépendre de ce droit. Un import est atomique, protégé par un verrou PostgreSQL par compte ; les calculs précèdent la transaction. Le même contenu/version ne crée pas de doublon. Un contenu modifié remplace le relevé du même jour (Europe/Paris), sans modifier les autres dates. Les maxima et la collection des monstres représentent le dernier import.

La version de calcul `2026.10-v2` corrige les paliers incomplets, les statistiques absentes et les combinaisons de vitesse. Les anciens relevés ne sont pas recalculés : les comparer peut révéler une rupture de méthode. Une combinaison impossible est enregistrée comme valeur manquante. Les exports indiquent l’identifiant exact des runes ; les moyennes des Top N utilisent les runes disponibles, sans compléter artificiellement par des zéros.

Le gain potentiel des recommandations est un maximum théorique. Optimisation évalue chaque rune séparément. Planification réserve chaque meule une seule fois dans chaque scénario, en tenant compte du set, de la qualité et des meules antiques. La recherche de vitesse inclut les valeurs actuelles principales et innées, avec une rune Intangible au maximum. Une Intangible ambiguë ne complète aucun set. Les bonus de bâtiment et de leader sont hors du total des runes.

Les classements distinguent dernier relevé et record personnel pour les scores, et conservent la date du score retenu. Le score Com2us global est la somme des scores du relevé ; les moyennes par set restent disponibles. Les paramètres de visibilité sont appliqués à partir des identifiants de compte/guilde.

## Vérification des régressions

```sh
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

Pour les tests PostgreSQL, fournir `TEST_DATABASE_URL` vers une **base de test dédiée**, avec les droits de création/suppression de schémas. La suite crée des schémas `test_<uuid>` temporaires ; elle n’utilise jamais `API_SQL` pour ses écritures. Sans cette variable, les tests de transaction utilisent SQLite. GitHub Actions exécute aussi PostgreSQL 16.

La suite couvre calculs, recherche exhaustive de vitesse, conservation des identifiants, classements/ex æquo, stocks, exports Excel, rollback/idempotence/suppression et navigation Streamlit en français/anglais avec comptes vides ou réduits. L’export de référence déjà présent dans le dépôt est utilisé comme contrôle d’intégration. Les essais locaux/CI ne remplacent pas la validation du schéma, des données et des services de l’installation réelle.

## Planification et comptes

La comparaison détaillée des imports, le stock limité de meules, les verrous et les préférences persistantes sont décrits dans [le guide de configuration et d’utilisation](docs/accounts-and-planning.md). Par défaut, un export valide permet de sauvegarder comme auparavant, sans connexion OIDC. Les pages d’historique et de classement sont accessibles après sauvegarde, et les calculateurs figurent en dernier dans le menu. Le mode OIDC strict reste une option explicite (`access.require_oidc = true`), désactivée par défaut.
