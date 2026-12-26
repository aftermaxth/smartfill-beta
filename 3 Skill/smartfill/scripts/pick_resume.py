"""Picks a resume by the job title, with the rules in resume-rules.json.

  pick_resume.py "Lab Test Intern" ["another title" ...]
  pick_resume.py --posting posting.txt "Engineering Intern"     the text only breaks a tie
  pick_resume.py --check                                        do all the files exist, do the examples in the rules come out right

Rules file: {"root": "folder", "file": "Name_Resume.pdf", "skip": ["words"], "rows": [{"id", "words", "file"?}], "fallback": "id", "examples": {"title": "id"}}
Words match from the start of a word: "manufactur" fits "Manufacturing". But "engine" would fit "Engineering": write "engines?\\b".
The first row that fits wins. If several fit, --posting counts their words in the text.
"""
import argparse, json, re, sys
from pathlib import Path
from sf_common import SKILL, load_config, read_json, utf8


def load(cfg, given):
    home = Path(cfg['home']).expanduser() if cfg['home'] else None
    p = Path(given or cfg['resume_rules'] or (home / 'resume-rules.json' if home else 'resume-rules.json'))
    if not p.is_absolute() and not p.is_file():
        p = next((d / p for d in (home, SKILL) if d and (d / p).is_file()), p)
    if not p.is_file():
        sys.exit(f'No resume rules at {p}. No resume yet? Make it first (profile step). Just one? Then no rules are needed: use that file everywhere.')
    d = read_json(p)
    if not isinstance(d, dict) or not isinstance(d.get('rows'), list):
        sys.exit(f'{p} needs "rows": the start of pick_resume.py shows how.')
    d['skip'] = [w.replace('++', r'\+\+') for w in d.get('skip', [])]  # C++ means the two signs, not a pattern
    for r in d['rows']:
        r['words'] = (r.get('words') or '').replace('++', r'\+\+')
    for w in [*d.get('skip', []), *(r.get('words') or '' for r in d['rows'])]:
        try:
            re.compile(w)
        except re.error as e:
            sys.exit(f'{p}: "{w}" is not a valid pattern ({e}). A sign such as ( or . needs \\\\ in front of it.')
    root = Path(d.get('root') or '.').expanduser()
    d['root'] = root if root.is_absolute() else p.parent / root
    return d


def where(d, row):
    return d['root'] / (row.get('file') or f'{row["id"]}/{d["file"]}')


def pick(d, title, posting=''):
    skip = next((w for w in d.get('skip', []) if re.search(rf'(?<!\w)(?:{w})(?!\w)', title, re.I)), None)
    fits = [r for r in d['rows'] if r.get('words') and re.search(rf'(?<!\w)(?:{r["words"]})', title, re.I)]
    why = 'title'
    if len(fits) > 1 and posting:
        n = {r['id']: len(re.findall(rf'(?<!\w)(?:{r["words"]})', posting, re.I)) for r in fits}
        fits.sort(key=lambda r: -n[r['id']])  # a tie keeps the order of the rules
        why = f'posting words {n}'
    row = fits[0] if fits else next((r for r in d['rows'] if r['id'] == d.get('fallback')), None)
    return dict(title=title, resume=row and row['id'], file=str(where(d, row)) if row else None, why=why if fits else 'nothing fits, general one',
                also=[r['id'] for r in fits[1:]], ask_first=f'the title has "{skip}", which the rules skip' if skip else None)


def main():
    utf8()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--home'), ap.add_argument('--config'), ap.add_argument('--rules'), ap.add_argument('--posting')
    ap.add_argument('--check', action='store_true'); ap.add_argument('titles', nargs='*')
    a = ap.parse_args()
    d = load(load_config(a.config, a.home), a.rules)
    if a.check:
        bad = 0
        for r in d['rows']:
            p = where(d, r)
            ok = p.is_file() and p.stat().st_size > 0
            bad += not ok
            print(f'{"ok     " if ok else "MISSING"} {r["id"]}: {p}')
        if d.get('fallback') not in [r['id'] for r in d['rows']]:
            bad += 1
            print(f'WRONG   "fallback" is {d.get("fallback")!r}, and no row has that id')
        for t, want in d.get('examples', {}).items():
            got = pick(d, t)['resume']
            bad += got != want
            print(f'{"ok     " if got == want else "WRONG  "} "{t}" gets {got}' + ('' if got == want else f', the rules say it should be {want}'))
        sys.exit(1 if bad else 0)
    text = Path(a.posting).read_text(encoding='utf-8') if a.posting else ''
    for t in a.titles:
        print(json.dumps(pick(d, t, text), ensure_ascii=False))


if __name__ == '__main__':
    main()
