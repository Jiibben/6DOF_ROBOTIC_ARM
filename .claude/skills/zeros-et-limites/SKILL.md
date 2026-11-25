---
name: zeros-et-limites
description: Refaire le zéro et les limites d'un axe du bras 6DOF, et tout ce qui en dépend (poses, séquences, tableau des valeurs en vigueur). À utiliser dès que Jibs dit qu'il a déplacé, démonté, reculé ou rapproché un aimant d'encodeur, que le bras « n'est pas droit à zéro », qu'un zéro a dérivé, que le bras est tombé ou a été bougé à la main moteurs relâchés, qu'une limite est fausse ou à réapprendre, qu'un servo du poignet ne lit plus 0° poignet droit, ou qu'il demande de recalibrer. Aussi avant tout mouvement vers les limites quand on ne sait plus si les zéros sont justes. Un zéro faux déplace toutes les limites d'autant sur le vrai bras sans qu'aucune lecture le montre.
---

# Zéros et limites

Tout est compté à partir du zéro de chaque axe : les limites apprises, les poses de `poses/poses.json`, les séquences écrites en angles, les bornes du balayage des encodeurs. Si un zéro est faux, tout le reste est décalé d'autant sur le vrai bras, et les encodeurs continuent d'afficher des valeurs parfaites.

C'est arrivé le 2026-11-24 : le zéro de J2 était faux de 25°. Un balayage lancé « à zéro d'après les encodeurs » aurait poussé l'épaule à 119° réels. C'est Jibs qui l'a vu (« attends là il est pas à 0 »), pas le programme. D'où la règle : **le zéro se contrôle à l'œil, par lui.**

Répondre à Jibs en français. Les valeurs en vigueur et leur historique sont dans `GUIDE_UTILISATION.md` section 6 ; ce qui est lu sur la carte (`zeros`, `limites`) fait foi, le tableau du guide est la sauvegarde. S'ils diffèrent, le dire avant de continuer.

## Dans quel ordre

Après une retouche d'aimant, ou quand on reprend le bras sans savoir :

1. **Gains des aimants** : `python3 tools/bras.py diag`. De 0 à 128, idéal vers 64, acceptable de 40 à 90 (très bas = aimant trop près, très haut = trop loin). Le gain ne dit rien du centrage de l'aimant.
2. **Zéro** de l'axe.
3. **Limites** de l'axe, réapprises en bout de course si le zéro a bougé de plus de quelques degrés. Les garder « puisqu'elles sont comptées depuis le zéro » ne suffit pas : après un aimant déplacé, l'échelle de l'encodeur peut avoir changé aussi.
4. **Poses et séquences** en angles, à revérifier à faible vitesse.
5. **Balayage des encodeurs** (skill `balayage-encodeurs`), qui dit si la retouche a amélioré la justesse.
6. Ensuite seulement, les réglages du mode flux.

J4 à J6 sont des servos à capteur interne : les aimants ne les concernent pas (voir plus bas).

## Contrôler un zéro

```
python3 tools/balayage_encodeurs.py --zero-seul --oui
```

Le bras va à zéro et s'y tient. Demander à Jibs s'il est bien droit : base à sa référence, épaule et coude verticaux, poignet droit. C'est un mouvement : demande explicite, lui présent, arrêt d'urgence à portée, ports libres (`fuser /dev/ttyUSB0 /dev/ttyUSB1` ne doit rien afficher).

## Refaire un zéro (J1 à J3)

Deux façons. Dans les deux, faire le zéro avant les limites.

**Au pas à pas**, quand l'axe peut être amené droit au moteur. `tools/jog.py` a besoin d'un vrai terminal : c'est Jibs qui le lance.

```
python3 tools/jog.py J2      # flèches pour bouger, « z » pose le zéro, « q » quitte (l'axe reste tenu)
```

**À la main**, quand le bras doit être remis droit moteurs relâchés :

1. Sur l'ordre explicite de Jibs, relâcher les axes concernés un par un : `python3 tools/commande.py principal "libre J2"`. Il n'y a pas de frein : J2 et J3 retombent s'il ne les tient pas. Le lui dire avant d'envoyer la commande.
2. Il met le bras droit et le dit.
3. `tiens`, puis `diag` (les axes déplacés sont marqués INCOHERENT jusque-là), puis `etat` : l'angle lu à ce moment est l'erreur de l'ancien zéro. La lui annoncer, c'est l'information utile.
4. `zero J2` enregistre la position.
5. Avant d'activer le mode flux : faire couper et remettre le 24 V, bras soutenu, puis `diag`. Après un déplacement à la main moteur relâché, le flux a fait dériver J2 de 12° le 2026-11-24 (cause supposée, non prouvée : la référence absolue de la carte moteur n'a pas suivi).

## Réapprendre les limites (J1 à J3)

Au pas à pas, par Jibs : aller en bout de course au petit pas, `m` d'un côté et `M` de l'autre. La limite est enregistrée 5° en retrait de la position montrée. Le pas à pas ne connaît que les plafonds de `config.h` (J2 ±95°), pas les limites apprises : il ne protège donc pas d'une butée, c'est Jibs qui regarde.

Messages du pas à pas : `GUIDE_UTILISATION.md`, « Si le pas à pas refuse ». « BUTEE ou blocage, sens interdit » se lève en repartant dans l'autre sens.

Tant qu'une limite n'a pas été revérifiée après un changement de zéro, ne pas s'y fier : pour un premier balayage, `--retrait 10`.

## Les servos du poignet (J4 à J6)

Leur zéro est 2048, le milieu de l'échelle du servo, obtenu par `centre Jx` poignet droit (décalage interne écrit dans le servo). `zero Jx 2048` seul ne suffit donc pas à le retrouver. Si un servo ne lit plus 0° poignet droit après une coupure du 12 V, refaire `centre` sur cet axe, servo relâché et poignet remis droit à la main par Jibs. Un servo ne franchit pas son passage de 4095 à 0 : c'est pour ça qu'on le garde centré.

## Reporter

- `GUIDE_UTILISATION.md` section 6 : le tableau, les commandes « pour tout remettre », et une ligne datée avec l'ancienne et la nouvelle valeur et l'erreur que l'ancien zéro donnait. Un zéro de J1 à J3 qui redérive sans qu'on y touche signe un aimant qui tourne sur son arbre : c'est cet historique qui permet de le voir.
- `tools/cinematique.py` (`LIMITES`, `PLAFONDS_CAD`) si une course a changé.
- `poses/poses.json` et `sequences/*.seq` : les rejouer à faible vitesse, Jibs présent, avant de s'y fier.
- `A_FAIRE.md` (skill `reste-a-faire`) : ce qui est refait et ce qui reste à revérifier.
