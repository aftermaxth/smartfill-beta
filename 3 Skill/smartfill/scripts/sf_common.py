"""Shared helpers: config, company names, tracker columns. Standard library plus openpyxl."""
import json, os, re, sys, tempfile, time, unicodedata
from pathlib import Path
from urllib.parse import urlsplit

SKILL = Path(__file__).resolve().parent.parent
CONFIG_NAME = 'smartfill-config.json'
POINTER = Path(os.environ.get('SMARTFILL_HOME_FILE') or Path.home() / '.smartfill-home')  # one line: where the job folder is
DEFAULTS = {
    'home': '', 'sign_name': '', 'intro': '', 'tracker_pattern': 'Job_Tracker_{n}.xlsx', 'followup_days': 14,
    'resume_rules': '', 'banned_phrases': [], 'one_line_topics': [], 'facts_files': ['profile.md'], 'company_families': {},
}
LEGAL = {'inc', 'llc', 'ltd', 'corp', 'corporation', 'co', 'company', 'usa', 'us', 'plc', 'gmbh', 'limited'}
FILLER = LEGAL | {'the', 'technologies', 'technology', 'industries', 'aerospace', 'space', 'systems', 'group', 'labs', 'energy',
                  'motors', 'robotics', 'controls', 'power', 'software', 'holdings', 'international'}


HIDDEN = re.compile(r'[\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff\x00-\x08\x0b\x0c\x0e-\x1f\x7f]')  # signs nobody sees, that hide or turn text


def clean(t):
    return HIDDEN.sub('', str(t or ''))


def excel():
    """openpyxl, or one plain sentence when it is missing."""
    try:
        import openpyxl
        return openpyxl
    except ImportError:
        sys.exit('The Python package openpyxl is missing. Ask the person first, then: python -m pip install openpyxl')


def read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8-sig'))
    except OSError as e:
        sys.exit(f'Cannot read {path}: {e.strerror}')
    except ValueError as e:
        sys.exit(f'{path} is not valid JSON: {e}')


def json_list(path, *keys):
    """The list in a JSON file, bare or under one of these keys."""
    d = read_json(path)
    if isinstance(d, dict):
        d = next((d[k] for k in keys if isinstance(d.get(k), list)), None)
    if not isinstance(d, list) or not all(isinstance(x, dict) for x in d):
        sys.exit(f'{path} must hold a list of entries, or one under "{keys[0]}".')
    return d


class Lock:
    """Two chats must not change the same file at once."""
    def __init__(self, path):
        self.p, self.me = Path(path).with_suffix('.lock'), f'{os.getpid()}-{time.time_ns()}'

    def __enter__(self):
        end = time.time() + 5
        while True:
            try:
                with open(self.p, 'x') as f:
                    f.write(self.me)
                return self
            except (FileExistsError, PermissionError):
                try:
                    if time.time() - self.p.stat().st_mtime > 60:
                        self.p.unlink(missing_ok=True)
                        continue
                except OSError:
                    pass
                if time.time() > end:
                    sys.exit(f'Another chat is changing {self.p.stem}. Try again in a moment. Nothing was changed.')
                time.sleep(0.1)

    def __exit__(self, *a):
        try:
            if self.p.read_text() == self.me:  # not a lock that somebody else took over
                self.p.unlink()
        except OSError:
            pass


def utf8():
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, 'reconfigure'):
            s.reconfigure(encoding='utf-8')


def args(*flags):
    """The command line with the shared options first, so "--home X" works before and after the command."""
    front, rest, it = [], [], iter(sys.argv[1:])
    for a in it:
        if a in flags:
            front += [a, next(it, '')]
        elif a.split('=')[0] in flags:
            front.append(a)
        else:
            rest.append(a)
    return front + rest


def load_config(path=None, home=None):
    """--config wins, then the file in the home folder, then one bundled with the skill, then plain defaults."""
    if not path and not home and not (SKILL / 'assets' / 'config.json').is_file() and POINTER.is_file():
        home = POINTER.read_text(encoding='utf-8').strip()
    if path and not Path(path).is_file():
        sys.exit(f'No config file at {path}')
    places = [path, Path(home) / CONFIG_NAME if home else None, SKILL / 'assets' / 'config.json']
    found = next((Path(p) for p in places if p and Path(p).is_file()), None)
    cfg = dict(DEFAULTS)
    if found:
        try:
            cfg.update(json.loads(found.read_text(encoding='utf-8-sig')))
        except ValueError as e:
            sys.exit(f'{found} is not valid JSON: {e}')
    if home:
        cfg['home'] = str(home)
    if re.search(r'[\\/]', cfg['tracker_pattern']) or cfg['tracker_pattern'].count('{n}') != 1:
        sys.exit(f'"tracker_pattern" must be a file name with {{n}} in the place of the number, like "My Jobs {{n}}.xlsx", not "{cfg["tracker_pattern"]}".')
    for k, rx in cfg['company_families'].items():
        try:
            re.compile(rx)
        except re.error as e:
            sys.exit(f'"company_families", {k}: "{rx}" is not a valid pattern ({e}).')
    return cfg


def need_home(cfg):
    h = Path(cfg['home']).expanduser() if cfg['home'] else None
    if not h or not h.is_dir():
        sys.exit(f'The home folder is not there: {h or "(not set)"}. Pass --home <folder>, or run setup_home.py.')
    return h


def write_json(path, data):
    """Write to a side file first, so a crash cannot leave half a file."""
    path = Path(path)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix='.tmp')
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


# ---------- company names ----------
def words(name):
    s = ''.join(c for c in unicodedata.normalize('NFKD', str(name or '')) if not '\u0300' <= c <= '\u036f')  # Cafe and Café are one name
    s = re.sub(r'\(.*?\)', ' ', s.lower()).replace('&', ' and ').replace("'", '').replace('\u2019', '')
    return re.sub(r'[\W_]+', ' ', s).split()


def _core(name):
    ws = words(name)
    while ws and ws[-1] in LEGAL:
        ws.pop()
    return ws[1:] if len(ws) > 1 and ws[0] == 'the' else ws


def family(name, families):
    s = ' '.join(words(name))
    return next((k for k, rx in (families or {}).items() if re.search(rf'\b(?:{rx})\b', s)), None)


def same_company(a, b, families=None):
    """True when two names mean one company. A shared first word alone is not enough."""
    fa, fb = family(a, families), family(b, families)
    if fa or fb:
        return fa == fb
    wa, wb = _core(a), _core(b)
    if not wa or not wb:
        return False
    if wa == wb or ''.join(wa) == ''.join(wb):
        return True
    short, long = sorted((wa, wb), key=len)
    return long[:len(short)] == short and all(w in FILLER for w in long[len(short):]) and len(''.join(short)) >= 5


ROLE_NOISE = {'intern', 'interns', 'internship', 'co', 'op', 'coop', 'student', 'summer', 'spring', 'fall', 'winter', 'engineer', 'engineering',
              'the', 'a', 'and', 'of', 'for', 'in', 'at', 'program', 'role', 'position', 'job', 'full', 'time'}


def role_words(role):
    return {w for w in words(role) if w not in ROLE_NOISE and not re.fullmatch(r'20\d\d|\d+', w)}


def same_role(a, b):
    wa, wb = role_words(a), role_words(b)
    if not wa or not wb:
        return wa == wb
    return len(wa & wb) / len(wa | wb) >= 0.6


# ---------- tracker ----------
ALIASES = {
    'company': ['company', 'employer', 'organization', 'organisation'], 'role': ['role', 'job title', 'position', 'title'],
    'type': ['type'], 'location': ['location'], 'priority': ['priority'], 'status': ['status'], 'deadline': ['deadline', 'due', 'closes'],
    'applied': ['date applied', 'applied on', 'applied date'], 'cover': ['cover letter'], 'link': ['link', 'url'],
    'job_id': ['req / job id', 'job id', 'req id', 'requisition'], 'contact': ['referral / contact', 'referral', 'contact'],
    'notes': ['notes', 'why it fits / notes'], 'updated': ['last update', 'updated'], 'confirmation': ['confirmation'],
    'next': ['next action'], 'follow_up': ['follow-up by', 'follow up by'], 'posting': ['posting'], 'done': ['applied?'],
}


def columns(ws):
    heads = {str(c.value).strip().lower(): c.column for c in ws[1] if c.value is not None}
    return {k: next(heads[a] for a in al if a in heads) for k, al in ALIASES.items() if any(a in heads for a in al)}


def apps_sheet(wb):
    if 'Applications' in wb.sheetnames:
        return wb['Applications']
    for ws in wb.worksheets:
        c = columns(ws)
        if {'company', 'role', 'status'} <= set(c):
            return ws
    sys.exit('This tracker has no sheet with Company, Role and Status columns in row 1.')


def records(ws):
    cols = columns(ws)
    if 'company' not in cols:
        print(f'The sheet "{ws.title}" has no Company column, so it is left out.', file=sys.stderr)
        return
    for r in range(2, ws.max_row + 1):
        if ws.cell(r, cols['company']).value:
            yield r, {k: ws.cell(r, c).value for k, c in cols.items()}


def newest_tracker(cfg, home, must=True):
    head, _, tail = cfg['tracker_pattern'].partition('{n}')
    rx = re.compile(re.escape(head) + r'(\d+)' + re.escape(tail))
    found = [(int(m[1]), p) for p in Path(home).iterdir() if p.is_file() and (m := rx.fullmatch(p.name))]
    if not found:
        if must:
            sys.exit(f'No tracker named {cfg["tracker_pattern"]} in {home}. Make one: tracker.py init')
        return None
    return max(found)[1]


def put_text(cell, v):
    """Text from a posting, an email or an export goes in as text. Excel must never run it as a formula."""
    if isinstance(v, str):
        v = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', v)
    if isinstance(v, str) and len(v) > 32767:
        print(f'{cell.coordinate}: Excel keeps 32767 characters per cell, the rest of this text is cut.')
    cell.value = v
    if isinstance(v, str) and v.startswith('='):
        cell.data_type = 's'
        cell.quotePrefix = True


def is_formula(cell):
    return cell.data_type == 'f'


def web_link(u):
    """The address, or None when it is not a plain web link (javascript:, file:, ...)."""
    s = urlsplit(str(u or '').strip())
    return str(u).strip() if s.scheme in ('http', 'https') and s.hostname and '@' not in s.netloc else None


def yes(v):
    return str(v or '').strip().lower() == 'yes'


def save_book(wb, path):
    path = Path(path)
    tmp = path.with_name(f'saving-{os.getpid()}.tmp')
    try:
        wb.save(tmp)  # a side file first: a crash cannot leave half a tracker
        os.replace(tmp, path)
    except PermissionError:
        sys.exit(f'{path.name} is open in Excel. Close it and run this again. Nothing was saved.')
    finally:
        tmp.unlink(missing_ok=True)
