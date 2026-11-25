---
name: flasher-carte
description: Compiler et flasher un firmware du bras 6DOF (firmware/ pour l'ESP32 principal J1 à J3, firmware_servos/ pour la carte Waveshare J4 à J6), ou faire un reset d'une carte. À utiliser dès qu'il est question de flasher, téléverser, uploader, « mettre le nouveau firmware », changer une constante de config.h et l'essayer sur le bras, faire un reset de l'ESP32, ou envoyer la commande `microstep`. Le bras n'a pas de frein et un reset de la carte principale peut le faire bouger ou tomber : ce skill dit quoi faire couper, quoi faire soutenir et quoi relire après, même quand la demande a l'air d'un simple « flashe-moi ça ».
---

# Flasher une carte du bras

Deux firmwares, deux cartes :

| Dossier | Carte | Axes | Port |
|---|---|---|---|
| `firmware/` | ESP32 principal | J1 à J3 (CAN) et encodeurs | `/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0` |
| `firmware_servos/` | Waveshare « Servo Driver with ESP32 » | J4 à J6 | fixé dans son `platformio.ini` |

Répondre à Jibs en français. Utiliser `uvx platformio` (la commande `pio` de son PC est cassée) et les noms de port `by-id` : `ttyUSB0` et `ttyUSB1` peuvent s'inverser.

## Pourquoi ce n'est pas une opération anodine

Il n'y a pas de frein. Le 2026-11-24, un flash de la carte principale fait sous tension a fait passer J2 de −15,6° à +2,7°, et plus tard le bras est tombé à l'horizontale après une coupure. La commande `microstep` a fait dériver J1 à J3 de 2 à 3°. La cause du mouvement au flash n'est pas établie (piste, non prouvée : pendant le reset de l'ESP32, GPIO 4 est tiré vers le bas et tient le bus CAN ; la résistance R9 de la carte porteuse est là pour ça). Tant que ce n'est pas compris, on agit comme si tout reset de la carte principale pouvait lâcher J1 à J3.

La carte des servos, elle, a gardé ses positions pendant ses flashes.

## La règle, et sa seule exception

Règle du projet (`GUIDE_UTILISATION.md` section 2, décision de Jibs du 2026-11-18) : **bras posé, 24 V et 12 V coupés avant tout flash, quelle que soit la carte.**

Exception : Jibs demande explicitement, pour ce flash-là, de le faire sous tension. Un accord donné pour un flash ne vaut pas pour le suivant : le redemander à chaque fois. Dans ce cas :

- carte des servos : il l'a toléré plusieurs fois, le poignet reste tenu ;
- carte principale : bras vertical et soutenu à la main pendant tout le flash, à deux ou trois personnes si possible. Le lui dire en toutes lettres avant de lancer : « soutiens le bras, je flashe la carte principale ».

Même précaution (bras soutenu) avant `microstep` et avant tout reset voulu de la carte principale.

## Marche à suivre

1. **Dire ce qui change.** Un seul changement par flash : avec deux changements, on ne sait plus lequel a produit l'effet (règle retenue le 2026-11-25 après une journée d'essais). Annoncer la constante ou la fonction modifiée, l'ancienne et la nouvelle valeur.

2. **Compiler d'abord, sans rien toucher au bras.**
   ```
   cd firmware            # ou firmware_servos
   uvx platformio run
   ```
   Les firmwares compilent sans avertissement (`-Wall -Wextra`) : un avertissement nouveau est à lire avant d'aller plus loin.

3. **Libérer le port.** Un seul programme par port. Si la webapp est connectée au vrai bras, la déconnecter (`python3 tools/diagnostic_flux/deconnecter.py`, ou Jibs clique « Déconnecter »), fermer `tools/jog.py` et `tools/bras.py`, puis vérifier : `fuser /dev/ttyUSB0 /dev/ttyUSB1` ne doit rien afficher. Ne rien envoyer sur un port pendant qu'un mouvement est en cours : le firmware arrête un `bouge` au moindre caractère reçu.

4. **Mettre le bras en sécurité** selon la règle ci-dessus, et attendre que Jibs dise que c'est fait (posé et hors tension, ou soutenu). Ne pas déduire son accord d'un message précédent.

5. **Flasher.**
   ```
   cd firmware && uvx platformio run -t upload --upload-port /dev/serial/by-id/usb-1a86_USB_Serial-if00-port0
   cd firmware_servos && uvx platformio run -t upload
   ```

6. **Vérifier que la carte répond** : `python3 tools/commande.py principal qui` (ou `servos`). La réponse donne le nom et la version du firmware. Si elle ne répond pas, la carte redémarrait encore : relancer une fois.

7. **Remettre sous tension**, bras dans une position où il tient seul, puis :
   - `python3 tools/bras.py diag` : toutes les lignes `OK` ou `AVERT`. Un axe déplacé hors tension reste marqué INCOHERENT jusqu'à ce `diag` ;
   - `zeros` et `limites` sur la carte flashée, comparés au tableau de `GUIDE_UTILISATION.md` section 6. Ils sont dans la mémoire permanente et survivent à un flash, mais un plafond de `config.h` modifié peut les resserrer : c'est le moment de le voir ;
   - les gains des aimants (lignes du `diag`) : celui de J3 a déjà bougé dans une chute ;
   - si le bras est retombé, J2 peut être au-delà de son plafond de 95° : le pas à pas refuse alors tout pas qui ne le ramène pas en dessous.

8. **Avant le premier mouvement**, contrôle du zéro à l'œil si le bras a été déplacé hors tension (skill `zeros-et-limites`), et si un axe a été relâché et bougé à la main, couper et remettre le 24 V avant le mode flux (skill `essai-flux`).

## Ce qui ne survit pas

- `courant J1 <mA>` n'est pas sauvegardé : J1 revient à 1600 mA à la coupure du 24 V.
- Les Kp des servos sont dans la mémoire des servos, pas dans le firmware : un flash ne les change pas, et le dépôt ne les contient pas (valeurs en vigueur dans `JOURNAL_2026-11-24_25.md`).

## Après

- Noter dans `A_FAIRE.md` (skill `reste-a-faire`) ce qui a été flashé et ce qui reste à valider sur le bras. Une constante flashée pour un essai et pas encore validée doit se lire comme telle dans son commentaire de `config.h`.
- Si une valeur en vigueur a changé (zéro, limite, retard, gain), la reporter dans `GUIDE_UTILISATION.md`.
- Le dépôt doit correspondre à ce qui tourne sur les cartes : ne pas laisser un `config.h` modifié et non flashé sans le dire.
- Commit seulement quand Jibs le demande.
