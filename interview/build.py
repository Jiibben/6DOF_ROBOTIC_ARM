#!/usr/bin/env python3
"""Construit interview/index.html (site de revision autonome) et
interview/QUESTIONS_ENTRETIEN.md a partir de interview/sections/*.md,
interview/questions/*.md et interview/assets/.

Besoin : pandoc (>= 3). Lancer : python3 interview/build.py
"""
import html
import json
import re
import subprocess
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
SECTIONS = sorted((ICI / "sections").glob("*.md"))
QUESTIONS = sorted((ICI / "questions").glob("*.md"))
GABARIT = (ICI / "assets" / "gabarit.html").read_text(encoding="utf-8")
FIGURE = (ICI / "assets" / "bras.svg").read_text(encoding="utf-8")
PROTOCOLE = (ICI / "assets" / "protocole_questions.md").read_text(encoding="utf-8")


def pandoc(md: str, prefixe: str) -> str:
    r = subprocess.run(
        ["pandoc", "-f", "markdown", "-t", "html", "--mathml",
         f"--id-prefix={prefixe}"],
        input=md, capture_output=True, text=True, check=False)
    if r.returncode != 0:
        sys.exit(f"pandoc a echoue ({prefixe}) :\n{r.stderr}")
    if r.stderr.strip():
        print(f"[pandoc {prefixe}] {r.stderr.strip()}", file=sys.stderr)
    return r.stdout


def titre(md: str, defaut: str) -> str:
    m = re.search(r"^# (.+)$", md, re.M)
    return m.group(1).strip() if m else defaut


COURTS = {"01": "Overview", "02": "Kinematics", "03": "Firmware J1-J3",
          "04": "Wrist servos", "05": "PC software", "06": "Electronics",
          "07": "Mechanics"}

# ---------- sections ----------
blocs, nav, noms = [], [], {}
for f in SECTIONS:
    num = f.name.split("_")[0]
    md = f.read_text(encoding="utf-8")
    t = titre(md, f.stem)
    noms[num] = COURTS.get(num, t)
    sid = f"s{num}"
    corps = pandoc(md, f"{sid}-")
    mots = len(re.findall(r"\w+", md))
    blocs.append(f'<section class="sec" id="{sid}" data-num="{num}" '
                 f'data-words="{mots}">{corps}</section>')
    court = COURTS.get(num, re.split(r"[:—(]", t)[0].strip())
    nav.append(f'<a href="#{sid}" data-num="{num}">{html.escape(court)}</a>')

# ---------- questions ----------
CHAMPS = [("Question", "qq"), ("Expected answer", "qa"),
          ("Follow-ups", "qf"), ("Traps", "qt")]


def decouper_question(qid: str, bloc: str):
    meta = dict(re.findall(r"^- (level|topic|type):\s*(.+)$", bloc, re.M))
    morceaux = {}
    motif = r"\*\*(Question|Expected answer|Follow-ups|Traps):\*\*"
    parts = re.split(motif, bloc)
    for i in range(1, len(parts) - 1, 2):
        morceaux[parts[i]] = parts[i + 1].strip()
    if "Question" not in morceaux:
        print(f"[question ignoree] {qid} : pas de **Question:**", file=sys.stderr)
        return None
    return meta, morceaux


md_q, total_q, md_banque = [], 0, []
for f in QUESTIONS:
    num = f.name.split("_")[0]
    src = f.read_text(encoding="utf-8")
    md_banque.append(src.strip())
    for m in re.finditer(r"^## (Q-[A-Z]+-\d+)\s*\n(.*?)(?=^## Q-|\Z)", src,
                         re.M | re.S):
        qid, bloc = m.group(1), m.group(2)
        sec = "01" if qid.startswith("Q-PROJ") else num
        r = decouper_question(qid, bloc)
        if not r:
            continue
        meta, morceaux = r
        lvl = meta.get("level", "intermediate").split()[0].strip(" |")
        typ = meta.get("type", "concept").split()[0].strip(" |")
        topic = meta.get("topic", "").replace('"', "'")
        md_q.append(f'::::: {{.q #{qid} data-sec="{sec}" data-level="{lvl}" '
                    f'data-type="{typ}" data-topic="{topic}"}}')
        for nom, cls in CHAMPS:
            if nom in morceaux:
                md_q.append(f"::: {cls}\n{morceaux[nom]}\n:::\n")
        md_q.append(":::::\n")
        total_q += 1

html_q = pandoc("\n".join(md_q), "")

noms_js = json.dumps(noms, ensure_ascii=False).replace("</", "<\\/")
mots_total = sum(len(re.findall(r"\w+", f.read_text(encoding="utf-8")))
                 for f in SECTIONS)

page = (GABARIT
        .replace("{{FIGURE}}", FIGURE)
        .replace("{{NAV}}", "".join(nav))
        .replace("{{SECTIONS}}", "\n".join(blocs))
        .replace("{{QUESTIONS}}", html_q)
        .replace("{{NOMS}}", noms_js)
        .replace("{{NB_Q}}", str(total_q))
        .replace("{{NB_MOTS}}", f"{mots_total:,}".replace(",", " ")))
(ICI / "index.html").write_text(page, encoding="utf-8")

(ICI / "QUESTIONS_ENTRETIEN.md").write_text(
    PROTOCOLE.replace("{{NB_Q}}", str(total_q)).rstrip() + "\n\n---\n\n"
    + "\n\n---\n\n".join(md_banque) + "\n", encoding="utf-8")

print(f"{len(SECTIONS)} sections, {mots_total} mots, {total_q} questions")
print(f"-> {ICI / 'index.html'}  ({(ICI / 'index.html').stat().st_size // 1024} Ko)")
print(f"-> {ICI / 'QUESTIONS_ENTRETIEN.md'}")
