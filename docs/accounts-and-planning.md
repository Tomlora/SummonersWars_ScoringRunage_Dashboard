# Comptes, préférences et planification

## Avant de déployer

Le fonctionnement historique est conservé par défaut : avec `API_SQL` configuré,
l'import d'un export valide propose la sauvegarde activée, sans connexion OIDC ni
rattachement administrateur. Le compte est reconnu par son identifiant dans l'export ;
sa propriété n'est donc pas certifiée. Une ancienne ligne dont `joueur_id=0` peut être
rattachée par pseudo comme auparavant, sans écraser l'identifiant d'un autre compte.

Installer `requirements.txt` et appliquer les migrations `20261005_import_manifest.sql`
puis `20261006_workspace_snapshots.sql` dans le schéma `sw`. Les tables historiques et
référentiels existants restent nécessaires. Les sauvegardes restent atomiques et
idempotentes. Après une sauvegarde, Évolution, Comparaison, les classements, les objectifs
et les autres pages de compte sont disponibles. Le menu est déplié, avec Calculateurs
en dernière section. Réimporter le JSON après cette mise à jour pour remplacer une
ancienne analyse locale qui n'avait pas pu être enregistrée.

Le référentiel des monstres est chargé dès qu'une base est configurée, même si la
sauvegarde est décochée. Le mode de démonstration ne consulte jamais la base. Sans
référentiel, les identifiants restent le recours pour les noms inconnus.

### OIDC strict : option désactivée par défaut

Aucun fichier de secrets OIDC n'est nécessaire pour le fonctionnement précédent.
La présence d'une configuration OIDC ou de rattachements existants n'active pas le
contrôle strict. Pour l'activer volontairement :

1. Définir explicitement `[access] require_oidc = true` dans les secrets du serveur.
2. Configurer un fournisseur OIDC et l'URL `https://votre-domaine/oauth2callback`, à
   partir de `.streamlit/secrets.example.toml`. Utiliser HTTPS et remplacer les
   valeurs d'exemple ; ne jamais versionner les vrais secrets.
3. Après vérification indépendante de la propriété du compte de jeu, ajouter un bloc
   `[[access.accounts]]` liant son `wizard_id` au couple exact `iss`/`sub` de l'identité.
4. En mode strict, les anciennes lignes `joueur_id=0` doivent être rattachées par
   l'administrateur : la correspondance de pseudo automatique est désactivée.
5. Valider connexion, déconnexion et révocation avec le fournisseur réel. Recharger
   les secrets/redémarrer les instances après modification. Le prochain rerun
   réévalue les droits ; les données déjà affichées ne peuvent pas être rappelées.

En mode strict uniquement, les écritures et pages privées exigent une identité
vérifiée et un rattachement serveur. L'expiration du jeton est vérifiée lorsqu'elle
est exposée. Les tests utilisent des identités contrôlées, sans appeler de fournisseur.
Les règles de visibilité des classements sont conservées dans les deux modes.
Référence : [authentification OIDC native de Streamlit](https://docs.streamlit.io/develop/concepts/connections/authentication).

## Utilisation

- **Changements entre imports** : sauvegarder deux exports distincts, même le même
  jour, puis choisir « Avant » et « Après ». La somme des contributions explique le
  changement du score runage. Les seuils 100/110/120 et les coefficients de set
  expliquent pourquoi un gain d'efficience ne change pas toujours le score. Les
  changements d'équipement sont distingués des améliorations. L'absence d'une rune
  ne prouve pas qu'elle a été vendue. Des versions de calcul différentes ne sont pas
  comparées. Aucun historique détaillé antérieur n'est inventé.
- **Planification → Protéger mes équipes** : sélectionner des identifiants de rune,
  des monstres ou des builds enregistrés, puis enregistrer les verrous. Les monstres
  sont identifiés par leur ID (deux exemplaires du même monstre restent distincts).
  Leurs runes actuelles sont protégées au prochain import. Un build protégé suit les
  six IDs de sa version enregistrée. Les IDs absents restent dans les préférences.
- **Plan de meulage** : filtrer par set et slot avant de réserver le stock, puis
  trier les résultats par gain, slot ou set. Le tableau compact peut afficher toutes
  les statistiques ; l'export Excel les contient toujours, avec le stock restant
  dans un deuxième onglet. Les en-têtes sont figés et les tableaux sont filtrables.
  Le plan réserve des quantités entières, sans réutiliser une
  meule sur plusieurs runes, et respecte les sets, qualités et runes antiques. Il
  privilégie par défaut le gain d'efficience maximal, puis les meules ordinaires en cas d'égalité
  avec une meule universelle. Une autre répartition peut donner un meilleur résultat.
  Une seule tentative par statistique est planifiée. Le jet réel peut être
  inférieur au maximum, voire n'apporter aucun gain. Aucun objet n'est consommé dans
  le jeu. Les gemmes et réappraisals ne sont pas simulés dans ce plan.
- **Fiche de rune** : l'image conserve la principale et l'innée. À côté figurent
  l'efficience actuelle, le gain du plan lorsqu'il existe et les maxima avec meules
  épiques (héroïques) ou légendaires. Les maxima concernent les runes 6★ +12 et plus,
  à statistiques actuelles, sans gemmes ni montée de niveau et indépendamment du
  stock. Les meilleurs jets existants sont conservés, y compris s'ils dépassent
  le maximum épique. Les limites antiques sont appliquées aux runes antiques.
- **Trouver un build** et **Meilleure vitesse** utilisent les runes +12 et plus,
  principales et innées comprises. « Libre » retire la contrainte du set de quatre
  ou de deux pièces. Les runes protégées restent exclues.
  En choisissant un monstre ou en saisissant sa vitesse de base, vous recherchez
  la meilleure vitesse totale, bonus Swift compris. Sans monstre, la recherche
  et son seuil portent sur la vitesse des runes seules. Les deux seuils sont
  indépendants. Les bâtiments et le leader ne sont pas inclus.
- Dans **Builds**, le tableau **Statistiques du monstre** indique la base à son
  niveau actuel, les valeurs fixes, les pourcentages, les bonus de sets actifs et
  les totaux. Les pourcentages de PV, d’ATQ et de DEF s’appliquent à la base.
  Avec 1 500 ATQ de base et +184 %, le total atteint 4 260 ATQ. Une rune qui
  apporte aussi +160 ATQ fixes porte ce total à 4 420. Une base absente de
  l’export laisse le total vide. Les artéfacts et les effets de combat sont exclus.
- **Préférences** : enregistrer pour conserver filtres, colonnes, critères et verrous
  sur le compte importé, après fermeture du navigateur. Les filtres nommés sont
  également persistants. Les actions/priorités utilisent des codes indépendants de
  la langue. Les objectifs se sauvegardent sur leurs propres pages. En mode local,
  exporter puis restaurer le JSON de préférences ; il ne contient pas l'export du
  joueur ni ses informations de connexion. Réimporter le même compte conserve les
  préférences de session ; changer de compte isole les préférences.

## Parcours et repères

- Après l'import, le bilan affiche les quatre scores en points, leur écart au
  dernier relevé du même compte et les runes nouvelles/améliorées/modifiées/absentes
  lorsque le détail précédent existe. La comparaison est préparée avant le
  remplacement d'une journée. Une méthode de calcul inconnue ou différente ne
  produit pas de delta. En mode local, le précédent import de la session sert de
  référence. Le statut confirme si l'historique a été enregistré ou si le fichier
  existait déjà ; « Ouvrir les résultats » conduit à la vue générale.
- Les classements proposent « Me retrouver », le rang du compte et l'écart au
  rang strictement supérieur, même si le compte n'est pas sur la page affichée.
  La recherche ne porte que sur les noms autorisés à l'affichage et conserve les
  rangs du périmètre choisi. Les ex æquo partagent le même rang.
- Les indicateurs, filtres de guilde, pages, recherches et périodes sont conservés
  pendant la navigation dans la session, avec des codes indépendants de la langue.
  Ils sont réinitialisés lors d'un nouvel import. Le résultat d'une recherche de
  build reste consultable ; après changement de critères ou de verrous, il faut
  relancer la recherche. Les préférences enregistrées décrites plus haut restent
  distinctes de ces choix temporaires d'affichage.
- Une fiche de rune commune à Optimisation, Planification et Mes tâches présente
  l'équipement, les statistiques et le gain maximal en points d'efficience. Elle
  permet de protéger une rune ou d'ouvrir sa tâche. Les tâches filtrées se
  sauvegardent sans effacer les tâches masquées ; une erreur annule l'ensemble de
  cette sauvegarde. Les anciens champs `note` sont repris lors de la mise à niveau
  de la table de tâches, au premier enregistrement.
- Évolution propose 30/90/365 jours ou tout l'historique, jusqu'au dernier relevé
  disponible (la date de fin est affichée). La sélection s'applique aux scores,
  paliers et détails par set. La progression absolue va du premier au dernier
  relevé de la sélection ; elle nécessite deux relevés de méthode connue identique.
- Mes données affiche les scores et le nombre d'imports détaillés avant de
  supprimer une journée entière. Changer de date renouvelle la confirmation.
  La liste est immédiatement actualisée après suppression d'un ancien relevé.
  Supprimer le relevé actuellement analysé ramène à l'import.
- Les libellés des parcours ci-dessus sont disponibles en français et anglais.
  Les scores sont des points ; les efficiences sont des pourcentages et leurs
  gains des points d'efficience. Une valeur indisponible n'est pas assimilée à zéro.

## Priorités et simulations

Dans **Vue générale**, les écarts reprennent la comparaison disponible à l’import.
Le bouton **Calculer mes priorités** propose jusqu’à trois runes non protégées.
Il répartit les meules du compte par gain d’efficience puis additionne les gains
par rune. Les filtres du plan détaillé restent indépendants. **Raccourcis**
permet de déplacer jusqu’à trois pages accessibles en tête du menu. Les choix
sont conservés avec les préférences du compte ou dans la session locale.

Dans **Optimisation**, les gains avec stock sont individuels et ne doivent pas
être additionnés. Le filtre de proximité retient les runes à trois points
d’efficience ou moins du prochain palier de 100, 110 ou 120 %. Une ligne cochée
ouvre la fiche par identifiant, même après un tri. Le mode détaillé et le
fichier Excel distinguent la SPD secondaire et le total de la rune.

Dans **Plan de meulage**, la priorité est appliquée avant la réservation.

- **Efficience** privilégie le gain individuel le plus élevé.
- **Vitesse** réserve uniquement des meules SPD et affiche le gain cumulé
  sur les runes concernées, qui ne constituent pas forcément un build.
- **Score runes** évalue les combinaisons par rune avec le coefficient du set.
  Les combinaisons qui franchissent un palier sont classées par points de score
  par meule, puis par gain de score. Une combinaison est réservée en entier
  ou écartée. Le plan ne teste pas toutes les répartitions possibles du stock.

Dans **Trouver un build**, en cas de vitesse insuffisante, le meilleur build
compatible avec les autres contraintes reste affiché. La simulation réserve
uniquement des meules SPD sur ces six identifiants. Il est possible de réduire
le nombre de tentatives ou d’écarter certaines runes du meulage sans changer
le build. Chaque scénario repart du stock importé. Les gains sont des maxima
avec les meilleurs jets. Aucun objet du jeu n’est modifié.

Dans la démo, choisissez **Lyra** et demandez 340 SPD. Ses 100 SPD de base,
les 212 SPD des runes et les 25 SPD de Swift donnent 337 SPD. Il manque 3 SPD,
que les trois meules peuvent apporter avec les meilleurs jets. Sur **Orionis**,
Swift ajoute 25,75 SPD pour une base de 103. La fiche arrondit le gain à 26 et
affiche 341 SPD avant meulage. L’export Excel reprend ce calcul.

Dans les tableaux avec **Filtrer par**, sélectionnez les critères voulus.
Vous pouvez par exemple sélectionner Swift ou Violent dans la liste des sets
et indiquer 110 comme efficience minimale. Les bornes sont incluses. Laissez
un champ vide pour ignorer cette limite. **Tout effacer** rétablit les lignes
de départ. **Mode avancé** donne accès aux groupes de conditions « et » et « ou ».

Depuis une fiche du plan, **Préparer la tâche** préremplit un objectif sur
le total de chaque sous-statistique, par exemple `SPD >= 35, HP% >= 15`.
Confirmer en enregistrant la ligne. Au prochain import du compte sauvegardé,
le suivi distingue objectifs atteints, encore à faire et runes absentes.
**Changements entre imports** applique les cibles ouvertes aux deux relevés.
Seuls les objectifs suivant ce format sont évalués automatiquement. Les notes
libres restent manuelles. La clôture est toujours à confirmer par le joueur.

Dans **Améliorations**, une rune ou un artéfact supérieur respecte tous les
seuils et en dépasse au moins un. Les égalités sont affichées séparément.
L’innée d’une rune est facultative et participe à la comparaison si sélectionnée.

## Conservation et suppression

`sw_rune_snapshots` conserve uniquement les statistiques normalisées de runes et leurs
contributions, indexées par compte, empreinte de fichier et version de calcul. Le JSON
complet n'est pas conservé. Les instantanés sont atomiques avec l'import. Réimporter
le même fichier ne les duplique pas ; un ancien import sans détail reçoit son premier
instantané lors de sa prochaine analyse. Les courbes historiques gardent un point
par jour. Supprimer une date supprime tous ses instantanés détaillés ; supprimer un
compte supprime aussi ses préférences/verrous. Aucun effacement automatique par âge
n'est effectué : surveiller le volume et appliquer la politique de conservation du
déploiement.

Les préférences d'un compte sont partagées entre ses sessions : la dernière
sauvegarde remplace la précédente. Après toute modification dans le jeu, refaire un
export pour recalculer stock et verrous sur un inventaire à jour.
