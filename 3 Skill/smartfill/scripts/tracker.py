"""Reads and updates the application tracker (.xlsx). Every write first keeps a dated copy in tracker-backups.

  tracker.py init                          make a new tracker from the built-in layout
  tracker.py info                          which file is used, its sheets, columns and counts
  tracker.py check --file postings.json    new, same posting, similar role, or company seen before
  tracker.py bump                          copy the newest tracker to the next number
  tracker.py add --file submitted.json     add submitted applications (company, role, url, applied, ...)
  tracker.py confirm --file emails.json [--dry-run]
                                           emails: [{"company","role"?,"job_id"?,"date","kind","by"?,"key"?}]
                                           kind: confirmed, rejected, interview, assessment, offer, unfinished
                                           by: the day an answer is due, for an interview or a test
  tracker.py due [--days 14]               deadlines, follow-ups and actions
  tracker.py compare old.xlsx new.xlsx     which cells differ
"""
import argparse, copy, datetime, json, re, shutil, sys
from contextlib import nullcontext
from pathlib import Path
from sf_common import Lock, excel, json_list, write_json
openpyxl = excel()
from openpyxl.formula.translate import Translator
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation
from sf_common import apps_sheet, args, columns, is_formula, load_config, need_home, newest_tracker, put_text, records, same_company, same_role, save_book, utf8

APPS = ['Company', 'Role', 'Type', 'Location', 'Priority', 'Status', 'Deadline', 'Date Applied', 'Cover Letter', 'Pay', 'Link', 'Req / Job ID',
        'Referral / Contact', 'Notes', 'Last Update', 'Confirmation', 'Next Action', 'Follow-Up By']
LEADS = ['Company', 'Role', 'Location', 'Term', 'Fits the rules?', 'Pay', 'Link', 'Posting', 'Priority', 'Notes', 'Applied?', 'Deadline']
CLOSED = {'rejected', 'withdrawn', 'accepted', 'declined'}
KINDS = {'unfinished': None, 'confirmed': None, 'rejected': 'Rejected', 'interview': 'Interview', 'assessment': None, 'offer': 'Offer'}
today = datetime.date.today


def day(v):
    if isinstance(v, datetime.datetime):
        return v.date()
    if isinstance(v, datetime.date):
        return v
    if isinstance(v, (int, float)) and 20000 < v < 80000:  # Excel's own day number
        return datetime.date(1899, 12, 30) + datetime.timedelta(days=int(v))
    t = str(v or '').strip()
    m = re.fullmatch(r'(\d{1,2})[/.](\d{1,2})[/.](\d{4})', t)
    try:
        if m:  # 12/28/2026 or 28.12.2026. 03/04/2026 can be both, so it is not read
            a, b, y = map(int, m.groups())
            return datetime.date(y, a, b) if b > 12 or a == b else datetime.date(y, b, a) if a > 12 else None
        return datetime.date.fromisoformat(t[:10])
    except ValueError:
        return None


def need_day(v, what):
    return day(v) or sys.exit(f'{what} needs a date as YYYY-MM-DD, got {v!r}')


def put_day(cell, d):
    cell.value = datetime.datetime(d.year, d.month, d.day)
    cell.number_format = 'yyyy-mm-dd'


def low(v):
    return str(v or '').strip().lower()


def load_list(path):
    return json_list(path, 'postings', 'emails', 'apps')


def init(cfg, home):
    if newest_tracker(cfg, home, must=False):
        sys.exit('There is a tracker already. Nothing was changed.')
    wb = openpyxl.Workbook()
    a = wb.active
    a.title = 'Applications'
    b = wb.create_sheet('To Apply')
    for ws, heads in ((a, APPS), (b, LEADS)):
        ws.append(heads)
        for c in ws[1]:
            c.font, c.fill = Font(bold=True, color='FFFFFF'), PatternFill('solid', fgColor='1F3864')
            ws.column_dimensions[c.column_letter].width = 44 if c.value in ('Role', 'Notes', 'Link') else 18
        ws.freeze_panes = 'C2'
        ws.auto_filter.ref = ws.dimensions
    for ws, col, vals in ((a, 'F', 'Wishlist,Applied,Interview,Offer,Accepted,Rejected,Withdrawn'), (a, 'E', 'High,Medium,Low'), (a, 'P', 'Yes,Not found,Incomplete'),
                          (b, 'H', 'Open,Watch,Closed'), (b, 'I', 'High,Medium,Low'), (b, 'K', 'Yes,No')):
        dv = DataValidation(type='list', formula1=f'"{vals}"', allow_blank=True)
        dv.add(f'{col}2:{col}1000')
        ws.add_data_validation(dv)
    p = home / cfg['tracker_pattern'].replace('{n}', '1')
    save_book(wb, p)
    print(f'Made {p}')


def backup(path):
    d = path.parent / 'tracker-backups'
    d.mkdir(exist_ok=True)
    to = d / f'{path.stem}.{datetime.datetime.now():%Y%m%d-%H%M%S-%f}{path.suffix}'
    try:
        shutil.copy2(path, to)
    except PermissionError:
        to.unlink(missing_ok=True)
        sys.exit(f'{path.name} is open in Excel. Close it and run this again. Nothing was saved.')
    return to


def is_id(v):
    return bool(re.search(r'\d{4,}|[0-9a-f]{8}-', low(v)))


def same_posting(x, r):
    url, link, jid = low(x.get('url')).rstrip('/'), low(r.get('link')).rstrip('/'), low(r.get('job_id'))
    if url and link and '/' in link.split('//')[-1] and url.split('//')[-1].split('?utm')[0] == link.split('//')[-1].split('?utm')[0]:
        return True
    return is_id(jid) and (jid == low(x.get('job_id')) or bool(re.search(rf'(?<![0-9a-z]){re.escape(jid)}(?![0-9a-z])', url)))


def check(cfg, wb, posts):
    rows = [(ws.title, r, rec) for ws in dict.fromkeys([apps_sheet(wb)] + ([wb['To Apply']] if 'To Apply' in wb.sheetnames else [])) for r, rec in records(ws)]
    out = []
    for i, x in enumerate(posts):
        res = dict(company=x['company'], role=x['role'], verdict='new', seen=[])
        for sheet, r, rec in rows:
            if sheet == 'To Apply' and low(rec.get('done')) != 'yes':
                continue  # a saved lead, not an application
            if low(rec.get('status')) == 'wishlist':
                continue
            if not same_company(x['company'], rec['company'], cfg['company_families']):
                continue
            v = 'same posting' if same_posting(x, rec) else 'similar role' if same_role(x['role'], rec.get('role')) else 'company before'
            res['seen'].append(dict(what=v, role=rec.get('role'), status=rec.get('status') or 'Applied', date=str(day(rec.get('applied')) or ''), job_id=str(rec.get('job_id') or ''), where=f'{sheet} row {r}'))
        for y in posts[:i]:
            if same_company(x['company'], y['company'], cfg['company_families']) and same_role(x['role'], y['role']):
                res['seen'].append(dict(what='similar role', role=y['role'], status='in this list', date='', where='this list'))
        for v in ('company before', 'similar role', 'same posting'):
            if any(s['what'] == v for s in res['seen']):
                res['verdict'] = v
        out.append(res)
    return out


def add(cfg, wb, posts):
    ws = apps_sheet(wb)
    cols, done, skipped = columns(ws), [], []
    for x in posts:
        if not x.get('company') or not x.get('role'):
            sys.exit(f'Every row needs a company and a role: {x}')
        if x.get('state') and x['state'] not in ('submitted', 'confirmed'):
            skipped.append(f'{x["company"]}, {x["role"]}: only {x["state"]}, not submitted')
            continue
        when = need_day(x.get('applied'), f'{x["company"]}: "applied"')
        res = check(cfg, wb, [x])[0]
        if res['verdict'] == 'same posting' or any(s['what'] == 'similar role' and low(s['role']) == low(x['role']) and not (x.get('job_id') and is_id(s['job_id']) and low(x['job_id']) != low(s['job_id']))
                                                    for s in res['seen'] if s['where'].startswith(ws.title)):
            skipped.append(f'{x["company"]}, {x["role"]}: already in the tracker')
            continue
        wish = next((r for r, rec in records(ws) if low(rec.get('status')) == 'wishlist' and same_company(rec['company'], x['company'], cfg['company_families']) and same_role(rec.get('role'), x['role'])), None)
        last = max([r for r, _ in records(ws)], default=1)
        r = wish or last + 1
        while not wish and any(c.value is not None and not is_formula(c) for c in ws[r]):  # a row without a company still holds something
            r += 1
        if not wish and last > 1:
            for c in range(1, ws.max_column + 1):
                a, b = ws.cell(last, c), ws.cell(r, c)
                b._style = copy.copy(a._style)
                if is_formula(a) and isinstance(a.value, str):
                    b.value = Translator(a.value, origin=a.coordinate).translate_formula(b.coordinate)
        vals = dict(company=x['company'], role=x['role'], type=x.get('type'), location=x.get('location'), priority=x.get('priority') or 'Medium',
                    status='Applied', link=x.get('url'), job_id=x.get('job_id'), contact=x.get('referral'), notes=x.get('note'), cover=x.get('cover'), confirmation='Not found')
        for k, v in vals.items():
            if k in cols and v is not None:
                put_text(ws.cell(r, cols[k]), v)
        for k, v in (('applied', when), ('updated', today()), ('deadline', day(x.get('deadline')))):
            if k in cols and v:
                put_day(ws.cell(r, cols[k]), v)
        if 'follow_up' in cols and not is_formula(ws.cell(r, cols['follow_up'])):
            put_day(ws.cell(r, cols['follow_up']), when + datetime.timedelta(days=int(cfg['followup_days'])))
        if ws.auto_filter.ref:
            ws.auto_filter.ref = re.sub(r'\d+$', str(max(r, ws.max_row)), ws.auto_filter.ref)
        if 'To Apply' in wb.sheetnames:
            t = wb['To Apply']
            tc = columns(t)
            for tr, rec in list(records(t)):
                if 'done' in tc and same_company(rec['company'], x['company'], cfg['company_families']) and (same_posting(x, rec) or low(rec.get('role')) == low(x['role'])):
                    t.cell(tr, tc['done']).value = 'Yes'
        done.append(f'row {r}: {x["company"]}, {x["role"]}')
    return done, skipped


def confirm(cfg, wb, mails, seen):
    """Match by job id, then company and role, then by count. Anything else is reported, never guessed."""
    ws = apps_sheet(wb)
    cols = columns(ws)
    missing = {'status', 'confirmation'} - set(cols)
    if missing:
        sys.exit(f'The tracker needs a column for: {", ".join(sorted(missing))}')
    rows = {r: rec for r, rec in records(ws)}
    hits, unsure, left = [], [], []
    taken = {}

    def usable(r, kind):
        s = low(rows[r].get('status'))
        if kind == 'confirmed':
            return low(rows[r].get('confirmation')) != 'yes' and s not in CLOSED
        return s not in CLOSED

    def closed(r, m):  # a new email about a row that is closed must not vanish
        if low(rows[r].get('status')) in CLOSED and m['kind'] != 'rejected':
            unsure.append((m, f'row {r} is {rows[r]["status"]}. Applied again? Then it needs its own row'))

    def early(r, m):  # an email cannot answer an application made after it; one day is left for time zones
        d = day(rows[r].get('applied'))
        return bool(d) and d > m['date'] + datetime.timedelta(days=1)

    def hit(r, m, how):
        if early(r, m):
            unsure.append((m, f'row {r} was applied {day(rows[r]["applied"])}, after this email. An earlier application, or a wrong date?'))
            return
        taken.setdefault(m['kind'], set()).add(r)
        hits.append((r, m, how))

    for m in mails:
        m = dict(m, kind=low(m.get('kind') or 'confirmed'))
        if m['kind'] not in KINDS:
            sys.exit(f'Unknown kind {m["kind"]!r}. Use: {", ".join(KINDS)}')
        m['date'] = need_day(m.get('date'), f'{m.get("company")}: "date"')
        if m.get('key') and m['key'] in seen:  # this very email was handled in an earlier run
            continue
        if m.get('by'):
            m['by'] = need_day(m['by'], f'{m.get("company")}: "by"')
        if m['kind'] == 'unfinished':  # a code or "complete your application" is not a receipt
            unsure.append((m, 'this application was not finished: finish it, or let it go'))
            continue
        firm = [r for r, rec in rows.items() if same_company(rec['company'], m.get('company'), cfg['company_families'])]
        if not firm:
            unsure.append((m, 'this company is not in the tracker'))
            continue
        free = [r for r in firm if usable(r, m['kind']) and r not in taken.get(m['kind'], set())]
        jid = low(m.get('job_id'))
        if jid and jid not in ('n/a', 'na', 'none', 'unknown', 'tbd', '-', '?'):
            exact = [r for r in firm if low(rows[r].get('job_id')) == jid]
            if len(exact) > 1 and m.get('role'):
                exact = [r for r in exact if low(rows[r].get('role')) == low(m['role'])] or exact
            if len(exact) > 1:
                unsure.append((m, f'{len(exact)} rows have this job id: {", ".join("row " + str(r) for r in exact)}'))
                continue
            if exact:
                if exact[0] in free:
                    hit(exact[0], m, 'job id')
                else:
                    closed(exact[0], m)
                continue
        if m.get('role'):
            named = [r for r in firm if low(rows[r].get('role')) == low(m['role'])] or [r for r in firm if same_role(rows[r].get('role'), m['role'])]
            if len(named) == 1:
                if named[0] in free:
                    hit(named[0], m, 'company and role')
                else:
                    closed(named[0], m)
            elif named:
                unsure.append((m, f'{len(named)} rows have a role like this: {", ".join("row " + str(r) for r in named)}'))
            else:
                unsure.append((m, 'the company is there, this role is not'))
            continue
        left.append((m, firm))
    groups = {}
    for m, firm in left:
        groups.setdefault((min(firm), m['kind']), []).append((m, firm))
    for (_, kind), g in groups.items():
        firm = g[0][1]
        free = [r for r in firm if usable(r, kind) and r not in taken.get(kind, set())]
        if kind == 'confirmed':  # an email can only confirm an application made on or before its day
            free = [r for r in free if low(rows[r].get('status')) != 'wishlist' and (not day(rows[r].get('applied')) or not all(early(r, m) for m, _ in g))]
        else:
            free = [r for r in free if low(rows[r].get('status')) != 'wishlist']
        if not free and kind == 'confirmed':
            for m, _ in g:  # all confirmed already, or the open ones were made later
                late = [r for r in firm if usable(r, kind) and r not in taken.get(kind, set()) and early(r, m)]
                if late:
                    unsure.append((m, f'names no role, and row {", ".join(map(str, late))} was applied after this email'))
            continue
        applied = {r: day(rows[r].get('applied')) for r in free}
        pairs = list(zip(sorted(free, key=lambda r: applied[r] or datetime.date.min), sorted(g, key=lambda t: t[0]['date'])))  # oldest application, oldest email
        if len(free) == len(g) and kind == 'confirmed' and any(early(r, m) for r, (m, _) in pairs):
            for m, _ in g:
                unsure.append((m, 'names no role, and an email here is older than the application it would belong to'))
        elif len(free) == len(g) and (kind == 'confirmed' or len(g) == 1):
            for r, (m, _) in pairs:
                hit(r, m, f'count, the email names no role ({len(g)} of {len(free)})')
        else:
            for m, _ in g:
                unsure.append((m, f'names no role: {len(g)} email(s) for {len(free)} open row(s) there'))
    for r, m, how in hits:
        put = lambda k, v: k in cols and setattr(ws.cell(r, cols[k]), 'value', v)
        status = low(rows[r].get('status'))
        if m['kind'] == 'confirmed':
            put('confirmation', 'Yes')
            if status in ('', 'wishlist', 'to apply'):
                put('status', 'Applied')
                if 'applied' in cols and not rows[r].get('applied'):
                    put_day(ws.cell(r, cols['applied']), m['date'])
        elif KINDS[m['kind']]:
            put('status', KINDS[m['kind']])
        if m['kind'] in ('interview', 'assessment', 'offer'):
            put('next', f'ACTION: answer the {m["kind"]} email of {m["date"]}' + (f' by {m["by"]}' if m.get('by') else ''))
        if m['kind'] == 'rejected':
            put('next', f'Closed. Rejected {m["date"]}.')
        if 'updated' in cols:
            put_day(ws.cell(r, cols['updated']), today())
        if 'notes' in cols:
            old = str(rows[r].get('notes') or '')
            note = f'{m["kind"].capitalize()} email {m["date"]}' + (', matched by count.' if how.startswith('count') else '.')
            if note not in old:
                put_text(ws.cell(r, cols['notes']), f'{old} {note}'.strip())
    return [(f'row {r}: {rows[r]["company"]}, {rows[r].get("role")}: {m["kind"]} {m["date"]}, by {how}', m.get('key')) for r, m, how in hits], \
           [f'{m.get("company")}, {m.get("role") or "no role named"}, {m["kind"]} {m["date"]}: {why}' for m, why in unsure]


def due(cfg, wb, days):
    end, out = today() + datetime.timedelta(days=days), {'deadlines': [], 'follow_ups': [], 'actions': [], 'no_confirmation': []}
    ws = apps_sheet(wb)
    odd = []

    def when(x, k, r, sheet):
        v = x.get(k)
        d = day(v)
        plus = re.fullmatch(r'=\$?[A-Z]+\$?\d+\+(\d+)', str(v or '').replace(' ', ''))
        if not d and plus and k == 'follow_up' and day(x.get('applied')):  # =H2+14
            return day(x['applied']) + datetime.timedelta(days=int(plus[1]))
        if not d and re.search(r'\d', str(v or '')) and not str(v).startswith('='):
            odd.append(f'{sheet} row {r}, {x["company"]}: {k.replace("_", " ")} {v!r}')
        return d
    for r, x in records(ws):
        st, name = low(x.get('status')), f'{x["company"]}, {x.get("role")}'
        d, a = when(x, 'deadline', r, ws.title), when(x, 'applied', r, ws.title)
        if st in ('wishlist', 'to apply', '') and d and today() <= d <= end:
            out['deadlines'].append((d, f'{name} (row {r})'))
        if st == 'applied' and a:
            f = when(x, 'follow_up', r, ws.title) or a + datetime.timedelta(days=int(cfg['followup_days']))
            if f <= today():
                rank = {'high': 0, 'medium': 1}.get(low(x.get('priority')), 2)
                out['follow_ups'].append((rank, f, f'{name}, applied {a}, {low(x.get("priority")) or "no"} priority (row {r})'))
            if low(x.get('confirmation')) not in ('yes',) and today() - a >= datetime.timedelta(days=2):
                out['no_confirmation'].append((a, f'{name} (row {r})'))
        if low(x.get('next')).startswith('action') and st not in CLOSED:
            by = re.search(r'\bby (\d{4}-\d\d-\d\d)', str(x['next']))
            out['actions'].append((day(by[1]) if by else d or a or today(), f'{name}: {x["next"]}'))
    if 'To Apply' in wb.sheetnames:
        for r, x in records(wb['To Apply']):
            d = when(x, 'deadline', r, 'To Apply')
            if d and today() <= d <= end and low(x.get('done')) != 'yes' and low(x.get('posting')) != 'closed':
                out['deadlines'].append((d, f'{x["company"]}, {x.get("role")} (To Apply row {r})'))
    for k, v in out.items():
        print(f'\n{k.replace("_", " ").capitalize()}{" after 2 days" if k == "no_confirmation" else ""}: {len(v) or "none"}')
        top = 15 if k in ('follow_ups', 'no_confirmation') else 40  # important and most overdue ones first
        for *_, d, t in sorted(v)[:top]:
            print(f'  {d}  {t}')
        if len(v) > top:
            print(f'  ... and {len(v) - top} more')
    if odd:
        print('\nDates I cannot read for sure, so they are not in the lists above. Write them as YYYY-MM-DD:')
        for t in odd:
            print('  ' + t)


def compare(old, new):
    a, b = openpyxl.load_workbook(old), openpyxl.load_workbook(new)
    n = 0
    for name in dict.fromkeys(a.sheetnames + b.sheetnames):
        if name not in a.sheetnames or name not in b.sheetnames:
            print(f'Sheet {name}: only in the {"new" if name in b.sheetnames else "old"} file')
            n += 1
            continue
        x, y = a[name], b[name]
        for r in range(1, max(x.max_row, y.max_row) + 1):
            diff = [f'{y.cell(r, c).coordinate}: {x.cell(r, c).value!r} -> {y.cell(r, c).value!r}' for c in range(1, max(x.max_column, y.max_column) + 1) if x.cell(r, c).value != y.cell(r, c).value]
            if diff:
                n += len(diff)
                print(f'{name} row {r}: ' + '; '.join(d[:140] for d in diff[:6]) + (f'; {len(diff) - 6} more' if len(diff) > 6 else ''))
    print(f'{n} difference(s) in the values. Colours and notes on cells are not compared.')


def work(a, cfg, path):
    wb = openpyxl.load_workbook(path)
    if a.do == 'info':
        ws = apps_sheet(wb)
        c, st = columns(ws), {}
        for _, x in records(ws):
            st[str(x.get('status'))] = st.get(str(x.get('status')), 0) + 1
        print(f'{path}\nSheets: {", ".join(wb.sheetnames)}\nColumns found: {", ".join(c)}\nRows: {sum(st.values())} {st}')
        missing = {'job_id', 'link', 'confirmation', 'applied', 'notes'} - set(c)
        return print(f'Not found: {", ".join(sorted(missing))}') if missing else None
    if a.do == 'due':
        return due(cfg, wb, a.days)
    if a.do == 'check':
        return print(json.dumps(check(cfg, wb, load_list(a.file)), ensure_ascii=False, indent=1))
    seen_file = path.parent / 'tracker-backups' / 'emails-seen.json'
    seen = set(json.loads(seen_file.read_text(encoding='utf-8'))) if seen_file.is_file() else set()
    if a.do == 'add':
        done, other = add(cfg, wb, load_list(a.file))
        label, keys = 'Not added', []
    else:
        got, other = confirm(cfg, wb, load_list(a.file), seen)
        done, keys, label = [t for t, _ in got], [k for _, k in got if k], 'Not certain, look at these yourself'
    if done and not a.dry_run:
        kept = backup(path)
        save_book(wb, path)
        if keys:
            write_json(seen_file, sorted(seen | set(keys)))
        print(f'{path.name} saved, {len(done)} row(s). Copy of the old one: {kept}')
    else:
        print('Dry run, nothing saved.' if done else 'Nothing to change.')
    for t in done:
        print('  ' + t)
    if other:
        print(f'{label}:')
        for t in other:
            print('  ' + t)


def main():
    utf8()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--home'), ap.add_argument('--config'), ap.add_argument('--tracker')
    sub = ap.add_subparsers(dest='do', required=True)
    for n in ('init', 'info', 'bump'):
        sub.add_parser(n)
    for n in ('check', 'add', 'confirm'):
        p = sub.add_parser(n); p.add_argument('--file', required=True); p.add_argument('--dry-run', action='store_true')
    p = sub.add_parser('due'); p.add_argument('--days', type=int, default=14)
    p = sub.add_parser('compare'); p.add_argument('old'); p.add_argument('new')
    a = ap.parse_args(args('--home', '--config', '--tracker'))
    if a.do == 'compare':
        return compare(a.old, a.new)
    cfg = load_config(a.config, a.home)
    home = Path(a.tracker).parent if a.tracker and not cfg['home'] else need_home(cfg)
    if a.do == 'init':
        return init(cfg, home)
    path = Path(a.tracker) if a.tracker else newest_tracker(cfg, home)
    if a.do == 'bump':
        m = re.search(r'(\d+)\D*$', path.stem) or sys.exit(f'{path.name} has no number in its name. Rename a copy to {cfg["tracker_pattern"].replace("{n}", "1")} first.')
        n = int(m[1]) + 1
        to = home / cfg['tracker_pattern'].replace('{n}', str(n))
        if to.exists():
            sys.exit(f'{to.name} is there already.')
        shutil.copy2(path, to)
        return print(f'{path.name} copied to {to.name}. The old one stays as it is.')
    with Lock(path) if a.do in ('add', 'confirm') and not a.dry_run else nullcontext():
        work(a, cfg, path)


if __name__ == '__main__':
    main()
