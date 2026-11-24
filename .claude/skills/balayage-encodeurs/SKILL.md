---
name: balayage-encodeurs
description: Balayage des encodeurs AS5600 de J1 à J3 du bras 6DOF (moteur contre encodeur, aller et retour, jusqu'aux limites) avec tools/balayage_encodeurs.py, pour mesurer le jeu, la justesse des encodeurs et l'écart de réduction. À utiliser dès que l'utilisateur parle de balayer, tester, vérifier ou étalonner les encodeurs, de « jog des encodeurs », de mesurer le jeu ou la justesse, ou qu'il vient de retoucher un aimant, un porte-aimant, un zéro ou une limite de J1, J2 ou J3 et veut savoir si c'est mieux qu'avant. Ce skill fait bouger le vrai bras : il dit aussi quoi vérifier et quoi demander avant.
---

# Balayage des encodeurs (J1 à J3)

`tools/balayage_encodeurs.py` met le bras à zéro puis fait parcourir à chaque axe toute sa course, par petits pas, dans les deux sens, en notant à chaque pas la position du moteur et l'angle lu par l'encodeur de l'articulation. Il en tire trois nombres par axe : le jeu, la justesse de l'encodeur, l'écart de réduction. Chaque balayage est comparé au précédent, ce qui répond à la question « est-ce mieux depuis que j'ai retouché l'aimant ? ».

Seuls J1, J2 et J3 ont un encodeur d'articulation. J4 à J6 sont des servos : ce balayage ne les concerne pas (ils sont seulement mis à zéro).

Répondre à l'utilisateur en français. Lancer les commandes depuis la racine du projet.

## Avant tout mouvement

Ce programme fait bouger un bras sans frein, pendant une demi-heure. Les règles du projet (`LLM_HANDOFF_firmware/CLAUDE.md`) s'appliquent : mouvement seulement sur demande explicite de l'utilisateur, lui présent, arrêt d'urgence à portée de main. Une demande de balayage est une demande explicite, mais la présence et le volume dégagé ne se devinent pas : les faire confirmer une fois, juste avant de lancer, en montrant le plan.

Toujours commencer par la vérification, qui ne bouge rien :

```
python3 tools/balayage_encodeurs.py --verifie
```

Elle affiche, et il faut lire avant de continuer :

- **Le diagnostic des encodeurs**, avec le gain de chaque AS5600 (0 à 128). Idéal vers 64, acceptable de 40 à 90. Un gain très bas veut dire aimant trop près, très haut trop loin. Le noter : c'est la première chose que l'utilisateur veut savoir après une retouche d'aimant.
- **La pose actuelle.** Si une ligne `ATTENTION : Jx est hors de ses limites apprises` apparaît, le bras est sans doute retombé sur une butée à la coupure du 24 V. Le programme sait l'en sortir (pas à pas du firmware, vers zéro, 20° au plus), mais il se fie pour cela à l'encodeur. Demander à l'utilisateur si le bras est bien physiquement dans cette position (par exemple avant-bras replié contre le bras) avant de lancer. Si la lecture ne correspond pas à ce qu'il voit, ne pas bouger : le zéro ou l'aimant est à revoir.
- **Les bornes de chaque axe** et d'où elles viennent, le nombre de pas et la durée.

Si la vérification échoue :

| Message | Cause probable |
|---|---|
| `carte … injoignable` | carte débranchée, ou port pris par un autre programme (`tools/jog.py`, `tools/bras.py`, la webapp en mode « Bras réel ») : un seul programme par port |
| `pas de reponse a 'qui'` | la carte redémarrait : relancer |
| `autodiagnostic en erreur` | lire les lignes `ERREUR` (`python3 tools/commande.py principal diag`) ; souvent le 24 V coupé ou un aimant non détecté |
| `limites non apprises` | apprendre les limites avec `tools/jog.py` (GUIDE_UTILISATION.md, section 5) |
| `… hors de ses limites : trop pour le ramener tout seul` | axe à plus de 20° de ses limites : zéro ou aimant faux, ou bras à ramener à la main avec `tools/jog.py` |

## Contrôler le zéro à l'œil

Tout le balayage est compté à partir des zéros enregistrés dans la carte. Si un zéro est faux, les bornes sont décalées d'autant sur le vrai bras, sans que rien dans les lectures ne le montre : le 2026-11-24, le zéro de J2 était faux de 25°, et un balayage jusqu'à +94° lus aurait poussé l'épaule à 119° réels, au-delà du contact entre pièces. C'est l'utilisateur qui l'a vu, pas le programme.

Donc, avant tout balayage, mettre le bras à zéro et faire regarder l'utilisateur :

```
python3 tools/balayage_encodeurs.py --zero-seul --oui
```

Lui demander si le bras est bien droit (base à sa référence, épaule et coude verticaux). Ne lancer le balayage qu'après son oui. S'il n'est pas droit, refaire le zéro avant :

1. sur son ordre explicite, relâcher les axes concernés, un par un (`python3 tools/commande.py principal "libre J2"`). Il n'y a pas de frein : J2 et J3 retombent s'il ne les tient pas ;
2. il met le bras droit à la main et le dit ;
3. reverrouiller (`tiens`), relancer `diag` (les axes déplacés à la main sont marqués INCOHERENT jusque-là), lire `etat` : l'angle lu à ce moment est l'erreur de l'ancien zéro, à lui annoncer ;
4. enregistrer le zéro (`zero J2`), noter l'ancienne et la nouvelle valeur dans `GUIDE_UTILISATION.md` section 6 ;
5. si le zéro a bougé de plus de quelques degrés, les limites apprises se sont déplacées d'autant sur le bras : le lui dire, et faire un premier balayage avec `--retrait 10` ou réapprendre les limites.

Un zéro qui dérive de nouveau sans qu'on y touche signe un aimant qui tourne sur son arbre.

## Jusqu'où va le balayage

Pour chaque axe, la plus serrée de deux bornes, moins `--retrait` (0,5°) :

- la **limite apprise** sur la carte, déjà 5° en retrait de la position montrée au pas à pas ;
- le **plafond du CAD** (`PLAFONDS_CAD` dans `tools/cinematique.py`) : premier contact entre deux pièces dans les maillages, moins 5°.

La marge de 5° est donc comptée des deux côtés, et le maillage ne peut que resserrer. Ne pas chercher à aller « jusqu'aux limites du maillage » au-delà des limites apprises : le maillage ignore les câbles, et sur J1 il ne donne aucune borne. Si l'utilisateur veut une course plus grande, la bonne voie est de réapprendre la limite avec `tools/jog.py`.

Les cartes vérifient elles-mêmes chaque ordre (`bouge` refuse toute cible hors limites et s'arrête si un moteur n'avance plus). Chaque pose est aussi contrôlée par la détection de collision de la webapp quand elle est disponible.

Le bras ralentit en approchant d'une limite : pas de 5° puis de 2° dans les 20 derniers degrés, et durée de chaque pas multipliée par une allure qui passe de 1,5 à 5.

## Lancer

Après le contrôle du zéro et la confirmation de l'utilisateur :

```
python3 tools/balayage_encodeurs.py --oui            # J1, J2, J3 : environ 30 min
python3 tools/balayage_encodeurs.py J3 --oui         # un seul axe : environ 10 min
```

Sans `--oui`, le programme demande de taper « oui » au clavier : c'est la forme à donner à l'utilisateur s'il le lance lui-même dans un terminal.

Un balayage complet dépasse la durée d'une commande ordinaire : le lancer en arrière-plan, ou un axe à la fois. Pour l'arrêter, envoyer un signal au programme (`kill <pid>`, ou Ctrl+C dans un terminal) : il arrête les deux cartes et les axes restent tenus sur place. Ne jamais couper le 24 V pour arrêter, J2 et J3 retomberaient ; l'arrêt d'urgence reste le dernier recours de l'utilisateur.

Réglages utiles (`--help` pour la liste) : `--pas`, `--pas-fin`, `--zone`, `--allure`, `--allure-limite`, `--retrait`. Pour un premier essai prudent après une retouche de zéro ou de limite : `--retrait 5`, puis le balayage normal si tout va bien.

`--simulation` fait tourner le même programme sur un bras simulé, sans matériel. Il sert à essayer une modification du script, pas à mesurer quoi que ce soit.

## Si le balayage s'interrompt

Le programme s'arrête au premier refus et dit pourquoi ; les axes restent tenus là où ils sont et les mesures déjà prises sont enregistrées. Ne pas relancer sans avoir compris :

- `mouvement arrete … hors limites` ou `n'avance plus` : une vraie butée, un câble tendu ou une limite trop large. Demander à l'utilisateur ce qu'il a vu.
- `encodeur a X deg pour une cible de Y` : l'encodeur n'a pas suivi (aimant, glissement de courroie).
- `Jx a bouge tout seul de …` : l'articulation s'est déplacée entre deux pas alors que le moteur était tenu. La transmission glisse (courroie qui saute une dent, poulie qui tourne sur son arbre) ou le moteur ne tient pas la charge. C'est arrivé sur J2 le 2026-11-24 : 9,6° d'un coup à 55°, bras penché. Ne pas relancer cet axe : le dire à l'utilisateur, c'est de la mécanique à reprendre.
- `… toucherait …` : la détection de collision refuse la pose ; rien n'a bougé pour ce pas.

Relancer repart de zéro pour les axes demandés : on peut ne redonner que les axes manquants.

## Lire le résultat

Tout est dans `logs/balayage_encodeurs/AAAA-MM-JJ_HHhMM/` : `rapport.md` (à lire), `mesures.csv` (toutes les mesures), `resume.json` (sert à la comparaison suivante). Écart = angle de l'encodeur − angle que donnerait le moteur seul, compté depuis le départ avec la réduction du firmware.

| Nombre | Ce qu'il mesure | Repères |
|---|---|---|
| Jeu | à un même angle, différence d'écart entre les deux sens : le jeu de la transmission | environ 2° connus sur J2, quelques dixièmes sur J1 et J3 ; il ne dépend pas des aimants |
| Justesse | écart moyen des deux sens, une fois retirée la droite qui passe au mieux : le défaut propre de l'encodeur (aimant excentré ou incliné) | c'est le nombre qui doit baisser après une bonne retouche d'aimant |
| Pente | l'encodeur avance de x % de plus que le moteur : erreur de réduction (nombre de dents) ou, si elle change avec l'aimant, défaut de l'encodeur | quelques dixièmes de % au plus si les réductions sont justes |
| Écart brut | étendue de l'écart sur la course, droite comprise | ce qu'un étalonnage logiciel aurait à corriger |

**J2 se lit autrement.** Le poids du bras garde le jeu toujours du même côté : il n'apparaît pas comme une différence entre aller et retour, mais comme une marche de l'écart quand le bras passe la verticale (environ 3° le 2026-11-24, entre −40° et +10°). Le « jeu » affiché est alors faible et la « pente » gonflée par cette marche : regarder le tableau par angle plutôt que les nombres du résumé.

Le tableau par angle montre où l'encodeur est faux : une bosse régulière sur un tour d'aimant signe un aimant excentré.

Le programme affiche aussi la comparaison avec le balayage précédent (jeu, justesse, pente). La redonner à l'utilisateur telle quelle, avec les gains du diagnostic, et dire ce qui n'a pas été mesuré (axes non faits, balayage interrompu).

## Après le balayage

- Le bras est à zéro (bras vertical), tenu. Avant de couper le 24 V, il faut le poser ou le soutenir.
- Reporter ce qui a changé dans `GUIDE_UTILISATION.md` (limites connues : jeu, justesse, gains) si l'utilisateur le demande.
- Après une retouche d'aimant, l'ordre est : gains (`diag`), zéro de l'axe (`tools/jog.py`, touche `z`), limites si le zéro a bougé, puis ce balayage. Un balayage fait avant de refaire le zéro mesure quand même le jeu et la justesse, mais ses bornes sont décalées d'autant.
- Tests du script, sans matériel : `python3 -m unittest discover -s tools -p "test_*.py"`.
