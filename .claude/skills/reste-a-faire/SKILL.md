---
name: reste-a-faire
description: Agenda du projet du bras 6DOF, tenu dans A_FAIRE.md à la racine du dépôt. À utiliser dès que l'utilisateur demande ce qu'il reste à faire, quoi faire maintenant, où on en est, la suite, la todo, l'agenda ou la checklist ; et aussi chaque fois qu'un point de la liste vient d'être fait, abandonné, ou qu'un nouveau point apparaît pendant le travail (fin de séance, après un essai sur le bras, après un commit). Lire le fichier avant de répondre, ne jamais répondre de mémoire.
---

# Ce qui reste à faire (A_FAIRE.md)

`A_FAIRE.md`, à la racine du dépôt, est la seule liste de ce qui reste à faire sur le projet. Jibs veut qu'elle serve d'agenda : je la lis quand il demande où on en est, et je la tiens à jour au fil du travail. Répondre en français.

## Quand Jibs demande ce qu'il reste à faire

1. Lire `A_FAIRE.md` en entier, maintenant. La liste change entre deux séances : ne pas répondre avec ce dont je me souviens.
2. Vérifier vite ce qui a pu bouger depuis la dernière mise à jour (date en tête du fichier) : `git log --oneline` depuis cette date, et le dernier `JOURNAL_*.md` s'il est plus récent. Si un point de la liste est manifestement fait, le dire et le cocher.
3. Répondre court : d'abord la section « En priorité », dans l'ordre, puis une ligne par autre section avec le nombre de points ouverts. Proposer par quoi commencer. Ne pas recopier tout le fichier, sauf s'il le demande.
4. Dire ce qui dépend de lui (un contrôle sur le bras, une décision) à part de ce que je peux faire seul.

## Quand quelque chose change

Mettre le fichier à jour tout de suite, sans attendre qu'il le demande, dès que :
- un point est fait : le cocher et le déplacer dans « Fait récemment », avec la date et le résultat en une ligne (un chiffre si c'est une mesure) ;
- un point est abandonné ou n'a plus de sens : le retirer, et dire pourquoi en une ligne dans « Fait récemment » ;
- un nouveau point apparaît (défaut trouvé, idée à essayer, chose promise pour plus tard) : l'ajouter dans la bonne section ;
- l'ordre des priorités change.

Règles d'écriture :
- Changer la date de « Dernière mise à jour ».
- Un point = une action vérifiable, avec ce qu'il faut pour la reprendre sans relire les journaux (fichier, commande, valeur de référence).
- Garder « En priorité » à trois ou quatre points au plus.
- Élaguer « Fait récemment » quand il dépasse une quinzaine de lignes : les plus anciens sont dans les journaux et dans git.
- Ne pas tenir une deuxième liste ailleurs (mémoire, journal) : y mettre un renvoi vers `A_FAIRE.md`.

## Ce que ce fichier n'est pas

- Pas un journal : le récit d'une séance va dans `JOURNAL_AAAA-MM-JJ.md`.
- Pas un mode d'emploi : `GUIDE_UTILISATION.md`.
- Les règles de sécurité du bras restent celles du projet (Jibs présent, bras soutenu avant tout reset de la carte principale, un seul programme par port) : cocher un point ne dispense pas de les suivre.

Commit : seulement quand Jibs le demande, ou avec le commit du travail qui a fait bouger la liste.
