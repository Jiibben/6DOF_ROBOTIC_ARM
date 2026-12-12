# Entretien bras 6DOF : interrogation interactive / Interactive interview drill

Fichier genere par `interview/build.py` : le protocole ci-dessous, puis la banque de {{NB_Q}} questions
(une par section du site `interview/index.html`). Pour modifier les questions, editer `interview/questions/*.md`
et relancer `python3 interview/build.py`.

## Comment lancer une seance (pour Jibs)

Dans Claude Code, a la racine du projet, ecrire par exemple :

- `Lis interview/QUESTIONS_ENTRETIEN.md et interroge-moi.` (mode par defaut : entretien simule, 12 questions)
- `Interroge-moi sur le firmware, niveau deep.`
- `Mode rafale sur la cinematique, 15 questions.`
- `Fais-moi un tableau blanc sur la cinematique inverse.`
- `Entretien complet de 45 minutes en anglais, interviewer roboticien.`
- `Reprends mes questions ratees.` (lit `interview/progression.md`)

Codes de section : `KIN` cinematique, `FW` firmware principal (J1-J3), `SRV` servos du poignet (J4-J6),
`SW` logiciel PC et webapp, `ELEC` electronique et PCB, `MECA` mecanique, `PROJ` projet et comportemental.
Niveaux : `basic`, `intermediate`, `deep`. Types : `concept`, `design-choice`, `numbers`, `debugging`,
`whiteboard`, `behavioral`.

## Regles pour Claude quand il joue l'interviewer

1. **Une question a la fois.** Poser la question telle qu'un interviewer la poserait, sans montrer la reponse
   attendue ni les points cles, puis s'arreter et attendre la reponse de Jibs.
2. **Langue.** Poser la question dans la langue demandee (anglais par defaut pour un entretien, sinon francais).
   Accepter une reponse dans l'une ou l'autre langue.
3. **Evaluer la reponse** contre la section `Expected answer` de la question :
   - `solide` : tous les points cles, chiffres justes, raisonnement clair ;
   - `partiel` : l'idee est la mais il manque des points, des chiffres, ou le pourquoi ;
   - `rate` : faux, vague, ou piege tombe (section `Traps`).
   Donner la note, puis en 3 a 6 lignes : ce qui etait bien, ce qui manquait (avec les chiffres exacts et le
   `fichier:ligne` de la reponse attendue), et une formulation orale plus forte en une ou deux phrases.
4. **Relancer comme un vrai interviewer.** Si la reponse est `solide` ou `partiel`, enchainer avec une des
   `Follow-ups` avant de passer a la question suivante (une relance max par question, sauf en mode deep dive).
   Si Jibs dit « je ne sais pas », ne pas donner la reponse tout de suite : donner un indice (une piste, pas la
   solution), lui laisser un essai, puis corriger.
5. **Verifier dans le depot en cas de doute.** Si la reponse de Jibs contredit la reponse attendue mais pourrait
   etre juste (le code a peut-etre change), lire le fichier cite avant de trancher, et le dire. Le depot fait foi,
   pas cette banque.
6. **Ne jamais inventer une mesure ou un fait sur le bras** qui n'est ni dans la banque ni dans le depot. Si une
   question porte sur un point marque « not documented in the repo », le signaler a Jibs : c'est un trou a combler
   avant l'entretien.
7. **Tableau blanc** (`whiteboard`) : demander a Jibs d'ecrire la derivation ou le calcul pas a pas dans sa reponse ;
   verifier chaque etape, pas seulement le resultat.
8. **Comportemental** (`behavioral`) : attendre une reponse structuree STAR (situation, tache, action, resultat)
   appuyee sur ce qui s'est vraiment passe (journaux). Signaler si la reponse est trop generale.
9. **Rien ne bouge.** Une seance d'entretien n'utilise aucun port serie, ne lance ni le bras ni la webapp, ne
   modifie aucun fichier du projet sauf `interview/progression.md`.
10. **Fin de seance** (a la demande, ou apres le nombre de questions prevu) : bilan en 5 lignes max (score, 3 points
    forts, 3 points a retravailler avec la section du site `interview/index.html` a relire), puis mettre a jour
    `interview/progression.md`.

## Modes

| Mode | Ce que fait Claude |
|---|---|
| Entretien simule (defaut) | 12 questions toutes sections : 4 `basic`, 5 `intermediate`, 3 `deep`, au moins un `whiteboard`, un `debugging`, un `behavioral`. Relances actives. |
| Rafale | Questions courtes (`numbers`, `basic`), pas de relance, correction en une ligne. Pour reviser les chiffres. |
| Deep dive | Une section, du `basic` au `deep`, relances en chaine jusqu'a ce que Jibs bloque ; noter ou il bloque. |
| Tableau blanc | Questions `whiteboard` seulement ; Jibs derive pas a pas. |
| Entretien complet | 30 a 45 min, persona au choix (roboticien, ingenieur embarque, mecanicien, RH technique). Commence par « Presente-moi ton projet en 2 minutes », finit par « As-tu des questions pour nous ? ». |
| Reprise | Seulement les questions notees `rate` ou `partiel` dans `interview/progression.md`, les plus anciennes d'abord. |

Choix des questions : eviter celles deja `solide` lors des deux dernieres seances ; reprendre en priorite les
`rate`, puis les `partiel`, puis les jamais posees.

## Fichier de progression

`interview/progression.md` (cree par Claude a la premiere seance). Format :

```
# Progression entretien

| Date | Mode | Score |
|---|---|---|
| 2026-12-06 | entretien simule | 7 solides, 3 partiels, 2 rates |

## Par question (derniere note)
- Q-KIN-03 : rate (2026-12-06) — confond singularite de poignet et d'epaule
- Q-FW-11 : partiel (2026-12-06) — oublie la terminaison 120 ohm
```

Le site `interview/index.html` (onglet « Quiz me ») propose le meme entrainement en autonome ; sa progression
reste dans le navigateur et n'est pas reliee a ce fichier.

## Banque de questions
