#!/usr/bin/env python3
"""
Regenerate BOM.md from the "BOM 6dof arm" Google Sheet.

The sheet is shared "anyone with the link can view", so its CSV export needs
no credentials. Edit the sheet, then run:

    python tools/update_bom.py            # fetch the sheet, write ../BOM.md
    python tools/update_bom.py --csv x.csv  # use a downloaded CSV instead

Sheet layout expected (first row = header):
    Name | quantity | price | links | notes | (blank) | Subtotal
A row with a name but no quantity and no price is a category header.
"""
from __future__ import annotations

import argparse
import csv
import io
import sys
import urllib.request
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

SHEET_ID = '18Od3ll4F_H2rmrQ0I_m_0f5xxN0C-lPjp6VvR7sWXGo'
GID = '0'
SHEET_URL = f'https://docs.google.com/spreadsheets/d/{SHEET_ID}/edit#gid={GID}'
CSV_URL = f'https://docs.google.com/spreadsheets/d/{SHEET_ID}/export?format=csv&gid={GID}'
OUT = Path(__file__).resolve().parent.parent / 'BOM.md'


def num(s: str) -> float | None:
    """'1,2' or '1.2' or '' -> float or None (sheet is in a fr locale)."""
    s = s.strip().replace("'", '').replace(' ', '')
    if not s:
        return None
    try:
        return float(s.replace(',', '.'))
    except ValueError:
        return None


def fmt(x: float | None) -> str:
    if x is None:
        return ''
    return f'{x:g}' if x != int(x) else f'{int(x)}'


def link_md(url: str) -> str:
    url = url.strip()
    if not url:
        return ''
    if not url.startswith('http'):
        return url                      # free text such as "salvage on old arm"
    host = urlsplit(url).netloc.removeprefix('www.')
    clean = url.split('?', 1)[0]        # drop tracking parameters
    if 'docs.google.com' in host:       # placeholder pointing back at the sheet
        return '*(no link yet)*'
    return f'[{host}]({clean})'


def fetch_csv() -> str:
    req = urllib.request.Request(CSV_URL, headers={'User-Agent': 'update_bom.py'})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode('utf-8-sig')


def render(rows: list[list[str]]) -> str:
    lines = [
        '# Bill of materials',
        '',
        f'Snapshot of the Google Sheet [BOM 6dof arm]({SHEET_URL}), '
        f'generated {date.today().isoformat()} by `tools/update_bom.py`.',
        '',
        '> Edit the sheet, not this file, then re-run the script.',
        '',
    ]
    header = '| Item | Qty | Unit price | Subtotal | Source | Notes |\n|---|---:|---:|---:|---|---|'
    in_table = False
    grand = None
    for r in rows[1:]:
        r = (r + [''] * 7)[:7]
        name, qty, price, link, notes, _, sub = (c.strip() for c in r)
        q, p, s = num(qty), num(price), num(sub)
        if not name and not link and s is not None and q is None:
            grand = s                   # final SUM row
            continue
        if not name and not link:
            continue
        if name and q is None and p is None:
            lines += ['', f'## {name}', '', header]
            in_table = True
            continue
        if not in_table:
            lines += ['', '## Items', '', header]
            in_table = True
        if s is None and q is not None and p is not None:
            s = q * p
        lines.append(f'| {name or "—"} | {fmt(q)} | {fmt(p)} | {fmt(s)} | {link_md(link)} | {notes} |')
    if grand is not None:
        lines += ['', f'**Total: {fmt(grand)}**', '']
    return '\n'.join(lines) + '\n'


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--csv', type=Path, help='use a local CSV export instead of fetching')
    ap.add_argument('--out', type=Path, default=OUT)
    a = ap.parse_args()
    text = a.csv.read_text(encoding='utf-8-sig') if a.csv else fetch_csv()
    rows = list(csv.reader(io.StringIO(text)))
    if not rows or rows[0][0].strip().lower() != 'name':
        print('unexpected sheet layout: first header cell is not "Name"', file=sys.stderr)
        return 1
    a.out.write_text(render(rows), encoding='utf-8')
    print(f'wrote {a.out} ({len(rows) - 1} rows)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
