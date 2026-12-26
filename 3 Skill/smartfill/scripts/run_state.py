"""Keeps one run on track: the 50 steps, every form's state, and the rules that must not be skipped.

  run_state.py [--home F] new --name "January batch"
  run_state.py next                                    what to do now
  run_state.py step 3 done --proof "test form showed Location as required"
  run_state.py step 4 blocked --why "waiting for the code"      (several at once, not for done: step 3-5 blocked --why ...)
  run_state.py add --company X --role Y --url https://...   (or --file postings.json)
  run_state.py set 3 approved --by person --proof "yes, all but number 2"
  run_state.py export --file submitted.json            the submitted forms, ready for tracker.py add
  run_state.py status | report | close

The state is one file, run.json, in <home>/SmartFill Runs/<date-n>/. A new chat picks it up with "next".
"""
import argparse, datetime, json, os, re, sys
from pathlib import Path
from urllib.parse import urlsplit
from sf_common import SKILL, Lock, args, clean, json_list, load_config, need_home, same_company, same_role, utf8, write_json

STEPS = json.loads((SKILL / 'assets' / 'steps.json').read_text(encoding='utf-8'))
BY_N = {s['n']: s for s in STEPS}
MAIN = ['lead', 'vetted', 'approved', 'opened', 'filled', 'checked', 'ready', 'submitted', 'confirmed']
SIDE = ['needs_person', 'skipped']
APPROVAL = 24
now = lambda: datetime.datetime.now().isoformat(timespec='seconds')


def runs_dir(home):
    return home / 'SmartFill Runs'


def good(path):
    """The run in this file, or None when it is damaged."""
    try:
        d = json.loads(path.read_text(encoding='utf-8-sig'))
    except (OSError, ValueError):
        return None
    return d if isinstance(d, dict) and {'name', 'steps', 'apps'} <= set(d) else None


def read(path):
    """run.json, or its last good copy when the file is damaged."""
    for p in (path, path.with_suffix('.bak')):
        d = good(p)
        if d:
            return d, p != path
    sys.exit(f'Cannot read {path} or its copy.')


def drop_approvals(d):
    """The copy is one change old, and that change may have taken a yes back. So every yes is asked for again."""
    lost = [x for x in d['apps'] if x.get('approved') and x['state'] not in ('submitted', 'confirmed')]
    for x in lost:
        x['approved'] = False
        x['log'].append(f'{now()} yes taken off: run.json was damaged')
        if x['state'] == 'approved':
            x['state'] = 'vetted'
    if lost:
        d['steps'][str(APPROVAL)] = {'state': 'pending', 'at': now(), 'why': 'run.json was damaged, ask for the yes again'}
        print('Ask the person again for their yes to: ' + '; '.join(f'{x["n"]} {x["company"]}, {x["role"]} ({x["url"]})' for x in lost))


def find_run(home, given):
    if given:
        p = Path(given)
        return p / 'run.json' if p.is_dir() else p
    key = lambda p: [int(x) for x in re.findall(r'\d+', p.parent.name)]
    alls = sorted((p for p in runs_dir(home).glob('*/run.json') if re.fullmatch(r'\d{4}-\d\d-\d\d-\d+', p.parent.name)), key=key, reverse=True)
    return next((p for p in alls if not read(p)[0].get('closed')), None)


def save(path, d):
    d['updated'] = now()
    if good(path):
        os.replace(path, path.with_suffix('.bak'))
    write_json(path, d)


def step_state(d, n):
    return d['steps'].get(str(n), {}).get('state', 'pending')


def clean_url(u):
    s = urlsplit((u or '').strip())
    if s.scheme not in ('http', 'https') or not s.netloc:
        sys.exit(f'Not a web address: {u!r}')
    if '@' in s.netloc:
        sys.exit(f'This address hides its real site, which is {s.hostname}: {u!r}. Do not use it.')
    if re.search(r'[\s<>"\[\]]', u.strip()):
        sys.exit(f'This address has signs in it that no job link has: {u!r}')
    if not s.netloc.isascii():
        print(f'CHECK: {s.hostname} has unusual letters. They can imitate another site: compare with the employer\'s own page.')
    return u.strip()


TRACKING = re.compile(r'(utm_\w+|gh_src|ref|refid|src|source|lever-source.*|lever-origin|fbclid|gclid|mc_\w+|trk|trackingid)=', re.I)


def url_key(u):
    """Two addresses with the same key are the same posting. Only who sent the visitor is left out."""
    s = urlsplit(u)
    q = '&'.join(sorted(x for x in s.query.split('&') if x and not TRACKING.match(x)))
    return f'{s.netloc.lower()}{s.path.rstrip("/")}?{q}'


def same_address(a, b):  # for a yes: a change to http counts too
    return url_key(a) == url_key(b) and urlsplit(a).scheme == urlsplit(b).scheme


EMPTY = re.compile(r'\W*(ok|okay|done|fine|good|checked|x|true)?\W*', re.I)


def thin(t):
    t = clean(t).strip()
    return bool(EMPTY.fullmatch(t)) or t.isascii() and len(re.findall(r'[a-z0-9]', t, re.I)) < 3


def do_step(d, a):
    s = BY_N.get(a.n) or sys.exit('Steps run from 1 to 50.')
    if a.state == 'done':
        if thin(a.proof):
            sys.exit(f'Step {a.n} needs --proof: {s["check"]}')
        if s['who'] == 'Person' and a.by != 'person':
            sys.exit(f'Step {a.n} is the person\'s own step. Mark it with --by person once they said so in the chat.')
    elif a.state in ('blocked', 'skipped') and not (a.why or '').strip():
        sys.exit('Say why with --why, so the next chat knows.')
    if a.n == APPROVAL and a.state == 'skipped':
        sys.exit('Step 24 is the person\'s yes to the exact postings. It cannot be skipped.')
    if APPROVAL < a.n <= 39 and a.state == 'done':
        if step_state(d, APPROVAL) != 'done':
            sys.exit('Step 24 (the person\'s yes) is not done, so nothing may be filled or handed over yet.')
        if not any(x.get('approved') for x in d['apps']):
            sys.exit('No form has the person\'s yes any more. Get it again (step 24), or skip this step with --why.')
    if a.n == APPROVAL and a.state == 'done' and not any(x.get('approved') for x in d['apps']):
        sys.exit('No form is marked approved. Mark each one first: set <number> approved --by person --proof "<their words>"')
    d['steps'][str(a.n)] = {'state': a.state, 'at': now(), **({'proof': a.proof} if a.proof else {}), **({'why': a.why} if a.why else {})}
    print(f'Step {a.n} {a.state}: {s["title"]}')


def add_app(d, x):
    company, role, url = x.get('company'), x.get('role'), clean_url(x.get('url'))
    if not company or not role:
        sys.exit('A posting needs a company, a role and a url.')
    hit = next((p for p in d['apps'] if url_key(p['url']) == url_key(url)), None)
    if hit:
        return print(f'Already listed as number {hit["n"]}: {hit["company"]}, {hit["role"]}')
    twin = next((p for p in d['apps'] if same_company(p['company'], company, d.get('families')) and same_role(p['role'], role)), None)
    keep = {k: x[k] for k in ('location', 'platform', 'route', 'resume', 'deadline', 'referral', 'note', 'rules') if x.get(k)}
    app = dict(n=max([p['n'] for p in d['apps']], default=0) + 1, company=company, role=role, url=url, state='lead', open=[], log=[], **keep)
    d['apps'].append(app)
    print(f'{app["n"]}: {company}, {role}' + (f'  CHECK: looks like number {twin["n"]} ({twin["role"]})' if twin else ''))


def set_app(d, a):
    x = next((p for p in d['apps'] if p['n'] == a.n), None) or sys.exit(f'No form number {a.n}.')
    if a.url and not same_address(clean_url(a.url), x['url']):
        x['log'].append(f'{now()} address changed from {x["url"]}; any approval is off')
        x.update(url=a.url.strip(), state='lead', approved=False, vetted=False)
        print(f'{a.n}: new address, so it needs vetting and a new yes.')
    for k in ('resume', 'route', 'note', 'referral', 'deadline', 'platform'):
        if getattr(a, k) is not None:
            x[k] = getattr(a, k)
    if a.open is not None:
        if set(x['open']) - {s.strip() for s in a.open.split(';')} and thin(a.proof):
            sys.exit('Boxes leave the open list only with --proof: what the page shows in them now. Still open: ' + '; '.join(x['open']))
        x['open'] = [s.strip() for s in a.open.split(';') if s.strip()]
    st = a.state
    if st:
        why = '; '.join(t.strip() for t in (a.proof, a.why) if t and t.strip())
        if x['state'] in ('submitted', 'confirmed') and st not in ('submitted', 'confirmed') and not (a.why or '').strip():
            sys.exit(f'{a.n} is {x["state"]} already. If that was a mistake, say so with --why.')
        if x['state'] == 'confirmed' and st == 'submitted' and not (a.why or '').strip():
            sys.exit(f'{a.n} is confirmed already, which is more than submitted.')
        if st in SIDE and not why:
            sys.exit('Say why with --why.')
        if st == 'approved' and (a.by != 'person' or thin(a.proof)):
            sys.exit('Only the person approves: --by person --proof "<their words in this chat>". A bare "ok": note what it answered, like "ok" to numbers 1 to 4.')
        if st == 'approved' and not x.get('vetted') and x['state'] in ('lead', 'skipped'):
            sys.exit(f'{a.n} is not vetted yet, so the person would approve it blind. Vet it first (steps 16 to 21).')
        if st in ('opened', 'filled', 'checked', 'ready') and not x.get('approved'):
            sys.exit(f'{x["company"]}, {x["role"]} has no yes from the person. Do not fill it.')
        if st in ('filled', 'checked') and thin(a.proof):
            sys.exit(f'"{st}" needs --proof: what was read back from the page.')
        if st == 'ready' and x['state'] != 'checked':
            sys.exit('Check the form first (steps 32 to 35), then mark it ready.')
        if st == 'ready' and x['open']:
            sys.exit('Required boxes are still open: ' + '; '.join(x['open']) + '. Use needs_person, or clear them with --open "" --proof "<what the page shows>".')
        if st == 'submitted' and (a.by not in ('person', 'email') or thin(a.proof)):
            sys.exit('"submitted" needs --by person or --by email, and --proof. A filled form is not a submitted one.')
        if st == 'confirmed' and (a.by != 'email' or thin(a.proof)):
            sys.exit('"confirmed" needs --by email and --proof: sender, subject, date.')
        if st in ('submitted', 'confirmed') and x['state'] in ('lead', 'vetted', 'approved', 'skipped') and not (a.why or '').strip():
            sys.exit(f'{a.n} is only {x["state"]}: this run never filled it. If the person did it by hand, add --why "filled by hand". Otherwise check the number.')
        if st in ('lead', 'skipped'):
            x['approved'] = False
        if st in ('lead', 'vetted'):
            x['vetted'] = st == 'vetted'
        again = st == 'approved' and not x.get('approved') and x['state'] in ('opened', 'filled', 'checked', 'ready', 'needs_person')
        if st == 'approved':
            x['approved'] = True
        if not again:  # a yes given again does not undo the filling
            x['state'] = st
        x['log'].append(f'{now()} {st}' + (f' by {a.by}' if a.by else '') + (f': {why}' if why else ''))
    if st == 'ready' and not x.get('resume'):
        print('No resume is noted for this form. Look which file is attached, then add --resume.')
    print(f'{x["n"]}: {x["company"]}, {x["role"]} is {x["state"]}' + (f' (open: {"; ".join(x["open"])})' if x['open'] else ''))


def counts(d):
    c = {}
    for x in d['apps']:
        c[x['state']] = c.get(x['state'], 0) + 1
    return ', '.join(f'{c[s]} {s}' for s in MAIN + SIDE if s in c) or 'no forms yet'


def show_next(d):
    left = [s for s in STEPS if step_state(d, s['n']) in ('pending', 'blocked')]
    print(f'Run "{d["name"]}": {50 - len(left)} of 50 steps settled. Forms: {counts(d)}.')
    for s in left:
        if step_state(d, s['n']) == 'blocked':
            print(f'BLOCKED step {s["n"]} {s["title"]}: {d["steps"][str(s["n"])]["why"]}')
    s = next((s for s in left if step_state(d, s['n']) == 'pending'), None)
    if s and s['n'] in (37, 38, 39) and d['apps'] and not any(x['state'] in ('ready', 'submitted', 'confirmed') for x in d['apps']):
        print('NO FORM IS READY. The handover can only say what is open. Settle the blocked steps above before the person submits anything.')
    rest = [x['n'] for x in d['apps'] if x['state'] == 'approved' and x.get('approved')]
    if s and s['n'] == 37 and rest:
        print(f'NOT FILLED YET: {len(rest)} approved form(s): {", ".join(map(str, rest))}. Before step 37, run: step 26-36 pending --why "next batch"')
    if not s:
        return print('No step is waiting. Settle the blocked ones, then: close')
    print(f'\nNEXT step {s["n"]} of 50, {s["phase"]}: {s["title"]}  [{s["who"]}]')
    for k, label in (('input', 'Needs'), ('action', 'Do'), ('check', 'Proof'), ('fail', 'If it fails')):
        print(f'  {label}: {s[k]}')


def report(d):
    mark = {'done': 'x', 'skipped': '-', 'blocked': '!', 'pending': ' '}
    print(f'# {d["name"]}\nStarted {d["started"]}, last change {d.get("updated", "")}. Forms: {counts(d)}.\n')
    if d['apps']:
        print('| # | Company | Role | State | Resume | Open for you |\n|---|---|---|---|---|---|')
        for x in d['apps']:
            cell = lambda v: re.sub(r'[\[\]<>]', ' ', re.sub(r'\s+', ' ', clean(v)).replace('|', '/'))
            link = x['url'].replace('(', '%28').replace(')', '%29').replace('|', '%7C')
            print(f'| {x["n"]} | {cell(x["company"])} | [{cell(x["role"])}]({link}) | {x["state"]} | {cell(x.get("resume"))} | {cell("; ".join(x["open"]) or (x["log"][-1].split(": ", 1)[-1] if x["state"] in SIDE else ""))} |')
    phase = None
    for s in STEPS:
        if s['phase'] != phase:
            phase = s['phase']
            print(f'\n## {phase}')
        st = d['steps'].get(str(s['n']), {})
        print(f'- [{mark[st.get("state", "pending")]}] {s["n"]}. {s["title"]}' + (f': {st.get("proof") or st.get("why")}' if st.get('proof') or st.get('why') else ''))


def main():
    utf8()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--home'), ap.add_argument('--config'), ap.add_argument('--run')
    sub = ap.add_subparsers(dest='do', required=True)
    p = sub.add_parser('new'); p.add_argument('--name', default='Applications'); p.add_argument('--another', action='store_true')
    for n in ('next', 'status', 'report'):
        sub.add_parser(n)
    p = sub.add_parser('export'); p.add_argument('--file', required=True)
    p = sub.add_parser('close'); p.add_argument('--why')
    p = sub.add_parser('step'); p.add_argument('n', help='a step, or 3-5, but not for done'); p.add_argument('state', choices=['done', 'blocked', 'skipped', 'pending'])
    p.add_argument('--proof'); p.add_argument('--why'); p.add_argument('--by', choices=['person', 'ai', 'claude'])
    p = sub.add_parser('add'); p.add_argument('--file')
    for k in ('company', 'role', 'url', 'location', 'platform', 'route', 'resume', 'deadline', 'referral', 'note'):
        p.add_argument('--' + k)
    p = sub.add_parser('set'); p.add_argument('n', type=int); p.add_argument('state', nargs='?', choices=MAIN + SIDE)
    for k in ('proof', 'why', 'url', 'resume', 'route', 'note', 'referral', 'deadline', 'platform'):
        p.add_argument('--' + k)
    p.add_argument('--open', help='what is left on this form: required boxes and wrong answers to replace, split by ;  ("" clears them)'); p.add_argument('--by', choices=['person', 'email', 'ai', 'claude'])
    a = ap.parse_args(args('--home', '--config', '--run'))
    cfg = load_config(a.config, a.home)
    home = need_home(cfg) if not a.run else None
    if a.do == 'new':
        home = home or need_home(cfg)
        old = find_run(home, None)
        if old and not a.another:
            d, _ = read(old)
            print(f'A run is still open: {old.parent.name} "{d["name"]}". Carry on with it, or use --another.\n')
            return show_next(d)
        day, k = datetime.date.today().isoformat(), 1
        runs_dir(home).mkdir(exist_ok=True)
        while (runs_dir(home) / f'{day}-{k}').exists():
            k += 1
        path = runs_dir(home) / f'{day}-{k}' / 'run.json'
        path.parent.mkdir()
        d = dict(name=a.name, started=now(), closed=None, steps={}, apps=[], families=cfg['company_families'])
        save(path, d)
        print(f'Started {path}\n')
        return show_next(d)
    path = find_run(home, a.run)
    if not path:
        sys.exit('No open run. Start one: run_state.py new --name "..."')
    with Lock(path):
        d, repaired = read(path)
        if repaired:
            print('run.json was damaged. Using the last good copy: check the latest entries.')
            drop_approvals(d)
        if a.do == 'export':
            subs = [dict({k: x[k] for k in ('company', 'role', 'url', 'location', 'deadline', 'referral', 'note', 'state') if x.get(k)},
                         applied=next(l[:10] for l in x['log'] if re.match(r'\S+ (submitted|confirmed)\b', l))) for x in d['apps'] if x['state'] in ('submitted', 'confirmed')]
            write_json(a.file, subs)
            print(f'{len(subs)} submitted form(s) in {a.file}. "applied" is the day it was noted here: correct it if they submitted on another day.')
        elif a.do == 'next':
            show_next(d)
        elif a.do in ('status', 'report'):
            report(d) if a.do == 'report' else print(f'{path}\nRun "{d["name"]}": {counts(d)}. ' + ', '.join(
                f'{sum(step_state(d, s["n"]) == st for s in STEPS)} steps {st}' for st in ('done', 'skipped', 'blocked', 'pending')))
        else:
            if a.do == 'step':
                m = re.fullmatch(r'(\d+)(?:-(\d+))?', a.n) or sys.exit('A step is a number, or a range such as 3-5.')
                if m[2] and int(m[2]) < int(m[1]):
                    sys.exit(f'The range {a.n} runs backwards.')
                if m[2] and a.state == 'done':
                    sys.exit('Each finished step needs its own proof. Ranges work for the other states.')
                for a.n in range(int(m[1]), int(m[2] or m[1]) + 1):
                    do_step(d, a)
            elif a.do == 'set':
                set_app(d, a)
            elif a.do == 'add':
                many = json_list(a.file, 'postings', 'apps') if a.file else [vars(a)]
                for x in many:
                    add_app(d, x)
            elif a.do == 'close':
                left = [s['n'] for s in STEPS if step_state(d, s['n']) in ('pending', 'blocked') and s['n'] != 50]
                if left and not a.why:
                    sys.exit(f'Steps not settled: {", ".join(map(str, left))}. Finish them, or close with --why.')
                d['closed'] = now()
                d['close_note'] = a.why
                if not a.why:
                    d['steps']['50'] = {'state': 'done', 'at': now(), 'proof': 'run closed'}
                print(f'Closed. Forms: {counts(d)}.')
            save(path, d)


if __name__ == '__main__':
    main()
