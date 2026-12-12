---
name: pcb-carte-porteuse
description: Modifier, régénérer, contrôler et exporter la carte porteuse du bras 6DOF (electronics/pcb/, projet KiCad écrit par des scripts Python). À utiliser dès que Jibs parle du PCB, de la carte porteuse, du circuit imprimé, de KiCad, des Gerber, de PCBWay, d'une nouvelle version de la carte, de déplacer un composant ou un bornier, de changer une empreinte ou un brochage, de refaire la feuille à l'échelle 1, de vérifier les liaisons ou le DRC, ou de préparer une commande. Les trois scripts de génération écrasent leurs sorties : ce skill dit dans quel ordre les lancer, quoi contrôler avant d'exporter et quels fichiers refaire à la main.
---

# Carte porteuse (`electronics/pcb/`)

La carte porte l'ESP32 principal (DevKit 30 broches) et le multiplexeur TCA9548A sur barrettes, leurs résistances, et les borniers vers le buck, le module CAN, l'adaptateur des servos et les trois encodeurs. Elle n'est pas dessinée à la main : des scripts écrivent le schéma, les empreintes et le routage.

Répondre à Jibs en français. L'historique des décisions, des versions et des revues est dans `electronics/PCB_HANDOFF_2026-11-20.md` ; ce qui reste à faire (mesures, achats, montage, commande) est dans `A_FAIRE.md`, section PCB. Les lire avant de proposer un changement.

## Où est la vérité

| Quoi | Où |
|---|---|
| Brochage de l'ESP32 et du TCA9548A | en tête de `generer_schema.py`, seule source |
| Liaisons attendues | `electronics/WIRING.md` 2.4 à 2.8, recopiées à la main dans `controle_liaisons.py` |
| Position des composants | `PLACEMENT` dans `generer_pcb.py`, en mm depuis le coin haut gauche |
| Version et date gravées | `generer_pcb.py` (texte de la sérigraphie) et `generer_schema.py` (cartouche) |

## Régénérer

Il faut KiCad 9 (`kicad-cli` et le module Python `pcbnew`). Depuis `electronics/pcb/`, dans cet ordre :

```
python3 generer_schema.py         # schéma, symboles
python3 generer_empreintes.py     # empreintes des deux modules
python3 generer_pcb.py            # placement, routage, plans de masse, PDF à l'échelle 1
python3 exporter_fabrication.py   # DRC + comparaison au schéma, puis Gerber et archive
```

Les trois premiers **écrasent** `carte_porteuse.kicad_sch` et `carte_porteuse.kicad_pcb`. Avant de les relancer, vérifier que la carte n'a pas été retouchée à la main dans KiCad : `git status` et `git diff --stat` sur le dossier, et demander à Jibs en cas de doute. Après une retouche à la main, on ne régénère plus : on corrige dans KiCad et on ne lance que `exporter_fabrication.py`, qui lit la carte telle qu'elle est sur le disque.

Monter la version et la date dans les deux scripts à chaque carte qui change : c'est ce qui permet de savoir quelle carte Jibs a en main.

## Contrôler

Trois contrôles, aucun ne remplace les autres :

1. **DRC et comparaison au schéma** : faits par `exporter_fabrication.py`, qui refuse d'exporter s'il reste un défaut ou si la comparaison n'a pas eu lieu. Attendu : 0 défaut, 0 liaison manquante, 0 écart.
2. **Liaisons recalculées depuis le cuivre** : `python3 controle_liaisons.py carte_porteuse.kicad_pcb`. Il ignore les noms de réseaux de KiCad et repart des pastilles, pistes, vias et plans de masse. Il rattrape donc une erreur commune au schéma et à la carte, que le DRC ne peut pas voir. Attendu : 16 réseaux conformes, aucune liaison en trop, les pastilles dessinées en plusieurs exemplaires reliées entre elles. Si la liste des liaisons change, la corriger d'après `WIRING.md`, pas d'après le schéma.
3. **Les pièces sur le papier** : Jibs imprime `carte_porteuse_echelle_1.pdf` à 100 % et pose les modules et les borniers dessus. Aucun logiciel ne tranche l'écartement d'un clone ou le diamètre d'une broche.

L'ERC donne 0 erreur et 22 avertissements `lib_symbol_issues` (bibliothèques absentes de la table du projet) : connus, ils ne touchent pas le schéma.

Pour un changement de fond (nouveau composant, brochage, alimentation), Jibs peut demander une revue par plusieurs agents, comme pour la v0.1 et la v0.4 : connexions, brochages, mécanique, électrique, fabrication, chacun avec les fichiers et pas avec la conclusion attendue. Cela coûte cher : seulement s'il le demande. Un simple reroutage se contente des contrôles 1 et 2, en le disant dans la passation (« pas relue par les agents »).

## Ce qui ne se régénère pas tout seul

Après une carte qui change, refaire aussi :

- `carte_porteuse_echelle_1_imprimante_uni.pdf` : la feuille agrandie de 100/96, pour l'imprimante de l'uni qui réduit à 96 % ;
- `carte_porteuse_apercu_dessus.png` et `_dessous.png`, puis leurs copies recadrées du README :
  ```
  magick electronics/pcb/carte_porteuse_apercu_dessus.png -background black -alpha remove -alpha off -fuzz 4% -trim +repage -resize 1400x -strip docs/media/carrier_board_top.png
  ```
  (même commande pour `dessous` vers `carrier_board_bottom.png`) ;
- `carte_porteuse_schema.pdf` ;
- un paragraphe « Carte vX.Y » dans `PCB_HANDOFF` : ce qui change, pourquoi, résultat des contrôles, ce qui n'a pas été revu ;
- la section « Carrier board » du `README.md` (version, dimensions, état) et `A_FAIRE.md`.

`fabrication/`, `fp-info-cache`, `*.kicad_prl` et les sauvegardes de KiCad sont ignorés par git : `carte_porteuse_gerbers.zip` est le fichier à garder et à envoyer.

## Commander

La commande et le paiement sont à Jibs. Ne jamais déposer, modifier ou payer une commande sans qu'il le demande pour cette fois-là. Préparer seulement :

- `carte_porteuse_gerbers.zip` refait après le dernier changement (vérifier sa date contre celle de `carte_porteuse.kicad_pcb`) ;
- les réglages : 2 couches, 1,6 mm, 5 pièces, « Tenting vias » ;
- la liste de ce qui doit être contrôlé avant (dans `A_FAIRE.md` : diamètre des broches de bornier contre les trous de 1,2 mm, mesure SDA–VIN du module).

Une carte déjà commandée ne se corrige plus : tout changement après le dépôt est une nouvelle version, à dire clairement à Jibs.

## Rappels de montage

Ils sont dans `A_FAIRE.md` : ouvertures des borniers vers le bord, buck réglé entre 5,0 et 5,2 V avant d'enficher l'ESP32, barrette femelle soudée dans la rangée qui correspond au module réel. Les servos sur la carte : le firmware regroupé (`firmware/src/servos/config.h`, 2026-12-12) utilise bien GPIO 17 (TX) et 16 (RX), comme le bornier X3.
