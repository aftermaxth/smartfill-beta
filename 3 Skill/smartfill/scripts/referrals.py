"""Matches your applications to people you know there, from LinkedIn's own data export.

  referrals.py [--home <folder>] build             refresh the Referrals sheet in the newest tracker
  referrals.py [--home <folder>] lookup "Company"  who can be named on a form for this company

It reads files only: it never opens LinkedIn, never sends a message, and never names someone
as a referrer unless that person's row says "OK to name" = Yes.
"""
import argparse, copy, csv, datetime, io, json, re, sys, zipfile
from pathlib import Path
from urllib.parse import quote
from sf_common import Lock, clean, excel
openpyxl = excel()
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation
from sf_common import apps_sheet, args, load_config, need_home, newest_tracker, records, same_company, save_book, utf8
from sf_common import put_text, web_link, yes
from tracker import backup

SHEET = 'Referrals'
HEAD = ['Company', 'Person', 'Their role', 'Works there', 'Your role(s)', 'Your status', 'Source', 'Profile',
        'OK to name', 'Contacted', 'Message to send', 'Connected on', 'Search your connections (past too)']
WIDTH = [22, 24, 34, 12, 44, 12, 20, 30, 12, 12, 70, 13, 34]
OPEN = {'applied', 'interview', 'wishlist', 'offer', 'to apply'}

PARTICLES = {'van', 'von', 'der', 'den', 'de', 'la', 'del', 'da', 'dos', 'di', 'du', 'le', 'bin', 'ibn', 'al', 'el', 'ter', 'ten', 'y'}

CFG = {}


def same(a, b):
    return same_company(a, b, CFG.get('company_families'))


def decode(b):
    try:
        return b.decode('utf-8-sig')
    except UnicodeDecodeError:  # saved again by Excel
        return b.decode('cp1252', errors='replace')


def export_text(places):
    """The newest Connections.csv, loose or inside LinkedIn's zip (read in place, nothing is unpacked)."""
    hits = []
    for d in map(Path, places):
        if d.is_file():
            hits.append(d)
        elif d.is_dir():
            hits += [p for g in ('*', '*/*') for p in d.glob(g) if re.fullmatch(r'connections.*\.csv' if p.parent != d else r'connections.*\.csv|.*linkedindataexport.*\.zip', p.name.lower())]
    for p in sorted(hits, key=lambda p: p.stat().st_mtime, reverse=True):
        if p.suffix.lower() == '.zip':
            if not zipfile.is_zipfile(p):
                print(f'{p} is damaged, so it is left out. Download it from LinkedIn again.')
                continue
            with zipfile.ZipFile(p) as z:
                name = next((n for n in z.namelist() if n.split('/')[-1].lower() == 'connections.csv'), None)
                if not name:
                    continue
                if z.getinfo(name).file_size > 50_000_000:
                    sys.exit(f'{p}: the contact list in it is far too big to be real.')
                return p, decode(z.read(name))
        return p, decode(p.read_bytes())
    return None, ''


def read_connections(text):
    lines = text.splitlines()
    top = next((i for i, l in enumerate(lines) if re.match(r'"?first name"?[,;\t]', l.lower())), None)  # notes come first
    if top is None:
        return []
    out = []
    for r in csv.DictReader(io.StringIO('\n'.join(lines[top:])), delimiter=re.match(r'"?first name"?(.)', lines[top].lower())[1]):
        r = {(k or '').strip().lower(): re.sub(r'\s+', ' ', clean(v)).strip() for k, v in r.items() if not isinstance(v, list)}
        name = f"{r.get('first name', '')} {r.get('last name', '')}".strip()
        if name and r.get('company'):
            out.append(dict(name=name, company=r['company'], role=r.get('position', ''), url=r.get('url', ''),
                            since=r.get('connected on', '')))
    return out


def applications(wb):
    txt = lambda v: str(v or '')
    out = [dict(company=txt(x['company']), role=txt(x.get('role')), status=txt(x.get('status')), people=txt(x.get('contact'))) for _, x in records(apps_sheet(wb))]
    if 'To Apply' in wb.sheetnames:
        for _, x in records(wb['To Apply']):
            if not txt(x.get('done')).lower().startswith('yes') and txt(x.get('posting')).lower() == 'open':
                out.append(dict(company=txt(x['company']), role=txt(x.get('role')), status='To apply', people=''))
    return out


def tracker_people(text):
    """Names already written in the tracker's Referral / Contact column."""
    out = []
    for part in re.split(r'[,;](?![^(]*\))', text):
        east = re.fullmatch(r'\s*([\u3400-\u9fff\uac00-\ud7a3\u3040-\u30ff]{2,8})\s*(\(.*\))?\s*', part)  # names written without a space
        m = east or re.fullmatch(r"\s*([^\W\d_][\w.'\u2019-]+(?: [^\W\d_][\w.'\u2019-]+){1,4})\s*(\(.*\))?\s*", part)
        if m and not any(w[0].islower() and w not in PARTICLES for w in m[1].split()[1:]) and not m[1][0].islower():
            out.append((m[1], (m[2] or '').strip('()')))
    return out


def message(name, company, roles, applied):
    name, company, *roles = (re.sub(r'\s+', ' ', clean(t)).strip() for t in (name, company, *roles))
    first = name.split()[0]
    role = roles[0]
    if len(role) > 90:
        role = 'summer internship'
    did = f'I applied for the {role} role at {company}' if applied else f'I am about to apply for the {role} role at {company}'
    intro = CFG.get('intro', '').strip()  # one true line about the person, from the config
    return ' '.join(x for x in (f'Hi {first},', intro, f'{did}.', 'Would you be open to a short chat about what your work there is like?',
                                'Any advice would help.', f'Thanks, {CFG.get("sign_name", "").strip()}'.rstrip(', ')) if x)


def match(apps, people):
    groups = []
    for a in apps:
        g = next((g for g in groups if same(g[0]['company'], a['company'])), None)
        g.append(a) if g else groups.append([a])
    rows = []
    for everyone in groups:
        g = [a for a in everyone if a['status'].lower() in OPEN]
        if not g:  # nothing open there any more
            continue
        company = g[0]['company']
        applied = [a for a in g if a['status'].lower() != 'to apply' and a['status'].lower() != 'wishlist']
        roles = list(dict.fromkeys(a['role'] for a in (applied or g)))
        status = 'Applied' if applied else 'To apply'
        found = {}
        for p in people:
            if same(company, p['company']):
                found[p['name'].lower() + (' ' + p['url'].lower() if p['name'].lower() in found else '')] = dict(p, there='Now', source='Your connection')
        for a in everyone:  # a contact noted on a rejected role still counts for the open one
            for name, note in tracker_people(a['people']):
                was = found.get(name.lower())
                if not was:
                    source = 'Your connection' if '1st connection' in note.lower() else 'Tracker contact'
                    found[name.lower()] = dict(name=name, company=company, role=note, url='', since='', there='Check', source=source)
        for p in found.values():
            rows.append(dict(p, company=company, roles=roles, status=status, applied=bool(applied)))
    rows.sort(key=lambda r: (r['source'] != 'Your connection', r['status'] != 'Applied', r['company'].lower(), r['name']))
    return rows


def search_url(company):
    # LinkedIn's own people search, first-degree only. It also finds past employers, which the export leaves out.
    return f'https://www.linkedin.com/search/results/people/?keywords={quote(company)}&network=%5B%22F%22%5D'


def write_sheet(wb, rows, companies):
    keep = {}
    if SHEET in wb.sheetnames:  # what the user typed survives a rebuild
        old = wb[SHEET]
        for cells in old.iter_rows(min_row=2, max_col=len(HEAD)):
            r = [c.hyperlink.target if c.hyperlink and c.column in (8, 13) else c.value for c in cells]  # the link, not its label
            if r[1]:
                keep[(str(r[0]).lower(), str(r[1]).lower(), str(r[7] or '').lower())] = dict(ok=r[8], sent=r[9], msg=r[10], row=r)
        at = wb.sheetnames.index(SHEET)
        for k in keep.values():
            k.update({f: 'Yes' for f in ('ok', 'sent') if yes(k[f])})  # "yes " and "YES" count too
            k['row'][8:10] = [k['ok'], k['sent']]
        wb.remove(old)
        ws = wb.create_sheet(SHEET, at)
    else:
        ws = wb.create_sheet(SHEET, min(2, len(wb.sheetnames)))
    ws.append(HEAD)

    def put_row(vals):
        r = ws.max_row + 1
        for i, v in enumerate(vals, 1):
            put_text(ws.cell(r, i), v)
    seen = set()
    for r in rows:
        k = (r['company'].lower(), r['name'].lower(), r['url'].lower())
        if k not in keep:  # the address was not known before: only when the name is there once
            same_name = [o for o in keep if o[:2] == k[:2] and (not o[2] or not k[2])]
            k = same_name[0] if len(same_name) == 1 and same_name[0] not in seen else k
        seen.add(k)
        was = keep.get(k, {})
        put_row([r['company'], r['name'], r['role'], r['there'], '; '.join(r['roles'][:4]), r['status'], r['source'],
                   r['url'], was.get('ok') or 'No', was.get('sent') or ('No' if r['source'] == 'Your connection' else None),  # blank: maybe emailed before
                   (was.get('msg') if was.get('sent') == 'Yes' else None) or message(r['name'], r['company'], r['roles'], r['applied']),
                   r['since'], search_url(r['company'])])
    for k, was in keep.items():  # a person the user added, or already dealt with, is never dropped
        if k not in seen and (was['ok'] == 'Yes' or was['sent'] == 'Yes' or str(was['row'][6] or '').strip().lower() == 'added by you'):
            put_row(was['row'][:len(HEAD)])
    have = {str(c.value).lower() for c in ws['A'][1:]}
    for c in companies:
        if c.lower() not in have:
            put_row([c] + [None] * 11 + [search_url(c)])
    last = max(ws.max_row, 2)
    head = apps_sheet(wb)['A1']
    for i, w in enumerate(WIDTH, 1):
        c = ws.cell(1, i)
        c.font, c.fill, c.alignment, c.border = map(copy.copy, (head.font, head.fill, head.alignment, head.border))
        ws.column_dimensions[c.column_letter].width = w
    body = apps_sheet(wb)['A2']
    for row in ws.iter_rows(min_row=2, max_row=last, max_col=len(HEAD)):
        for c in row:
            c.font = copy.copy(body.font)
            c.alignment = Alignment(vertical='top', wrap_text=c.column in (3, 5, 11))
            if c.column in (8, 13) and web_link(c.value):
                c.hyperlink = web_link(c.value)
                c.value = 'Open profile' if c.column == 8 else 'Search'
                c.font = Font(name=body.font.name, size=body.font.sz, color='0563C1', underline='single')
        if row[8].value == 'Yes':
            row[8].fill = PatternFill('solid', fgColor='C6EFCE')
    dv = DataValidation(type='list', formula1='"Yes,No"', allow_blank=True)
    dv.add(f'I2:J{last + 200}')
    ws.add_data_validation(dv)
    ws.freeze_panes = 'C2'
    ws.auto_filter.ref = f'A1:M{last}'
    return ws


def lookup(wb, company):
    if SHEET not in wb.sheetnames:
        return dict(company=company, name_on_form=None, ask_first=[], note='No Referrals sheet yet, so nobody can be named. Build it once they have their LinkedIn export.')
    ok, ask, other = [], [], []
    low = lambda v: str(v or '').strip().lower()
    for r in wb[SHEET].iter_rows(min_row=2, max_col=9, values_only=True):
        r = (*r, *[None] * 9)[:9]
        if r[1] and same(company, r[0]):
            (ok if yes(r[8]) else ask).append(r[1])
            if yes(r[8]) and low(r[0]) != low(company):
                other.append(f'{r[1]} is listed under "{r[0]}"')
    return dict(company=company, name_on_form=ok[0] if ok else None, ask_first=ask,
                note='Named only because "OK to name" is Yes.' if ok else 'Nobody has agreed to be named: answer "No referral" or leave it blank.', **({'check_same_company': other} if other else {}))


def build(a, home, path):
    wb = openpyxl.load_workbook(path)
    src, text = export_text(a.connections or [home, Path.home() / 'Downloads'])
    people = read_connections(text)
    apps = applications(wb)
    rows = match(apps, people)
    companies = []
    for x in apps:
        if x['status'].lower() in OPEN and not any(same(x['company'], c) for c in companies):
            companies.append(x['company'])
    write_sheet(wb, rows, companies)
    backup(path)
    save_book(wb, path)
    mine = sum(r['source'] == 'Your connection' for r in rows)
    print(json.dumps(dict(tracker=path.name, export=str(src) if src else None, connections=len(people), companies=len(companies),
                          your_connections=mine, tracker_contacts=len(rows) - mine), ensure_ascii=False))
    if not src:
        print('No LinkedIn export found. LinkedIn: Settings > Data privacy > Get a copy of your data > Connections.')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--home')
    ap.add_argument('--config')
    ap.add_argument('--connections', action='append')
    ap.add_argument('--tracker')
    ap.add_argument('do', choices=['build', 'lookup'])
    ap.add_argument('company', nargs='?')
    a = ap.parse_args(args('--home', '--config', '--tracker', '--connections'))
    CFG.update(load_config(a.config, a.home))
    home = need_home(CFG)
    path = Path(a.tracker) if a.tracker else newest_tracker(CFG, home)
    if a.do == 'lookup':
        if not a.company:
            ap.error('lookup needs a company name')
        return print(json.dumps(lookup(openpyxl.load_workbook(path, read_only=True), a.company), ensure_ascii=False))
    with Lock(path):
        build(a, home, path)


if __name__ == '__main__':
    utf8()
    main()
