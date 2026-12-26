"""Finds answers that must not go into a form. Run it before sending, or on a worker's transcript after a fill.

  lint_answers.py answers.json
  lint_answers.py worker.jsonl          a Claude Code transcript: reads the smartfill_fill_answers calls in it

answers.json: [{"form": "Acme, Test Intern", "question": "...", "answer": "...", "options": ["..."]?, "id"?}]
Errors must be fixed. Warnings need a look. It points at numbers and funding rounds that are in neither the profile nor the posting,
but it cannot tell whether a story is true: read the answers for that.
"""
import argparse, json, re, sys
from difflib import SequenceMatcher
from pathlib import Path
from sf_common import HIDDEN, SKILL, clean, json_list, load_config, utf8

NOTE = re.compile(r"\b(UNKNOWN|TODO|TBD|FIXME|PLACEHOLDER|LOREM IPSUM)\b|as an ai\b|language model|^\s*[\[{<].*[\]}>]\s*$|\[(your|company|name|role|insert)[^\]]*\]", re.I)
ASIDE = re.compile(r'\bnot sure\b|\b(ask|leave (this )?(open )?(for|to)|left for|check with) (the )?(user|person|applicant)\b', re.I)  # a note only when it is the whole answer
SECRET_Q = re.compile(r'\b(password|passcode|social security|ssn|passport (no|number)|driver.?s licen[cs]e (no|number)|credit card|card number|cvv|bank account|routing number|one[- ]time code|verification code|security code|captcha|tax id|taxpayer id\w*|itin|social insurance (no|number)|national insurance (no|number)|aadhaar|iban|pin(?! code)|otp|2fa|two[- ]factor|recovery code)\b', re.I)
SECRET_A = re.compile(r'\b\d{3}-\d{2}-\d{4}\b|\b(?:\d[ -]?){13,16}\b|\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){3,7}\b')
SELF = re.compile(r'\b(gender|race|ethnicity|hispanic|veteran|disabilit\w+|pronouns?|sexual orientation|transgender)\b', re.I)
LEGAL = re.compile(r'\b(signature|sign here|arbitration|background check|i certify|i attest|under penalty|submitted (directly )?by the applicant)\b', re.I)
CONTROL = re.compile(r'^(select|input|choice|combo|editable|file|slider|question)_\d+$', re.I)
REF = re.compile(r'=([0-9]{1,4}:sf_[0-9]{1,5}|[a-z]{1,2}([0-9]{1,4}[.])?[0-9]{1,5})')  # repeats another answer of the same call
MAIL = re.compile(r'[\w.+-]+@[\w-]+(?:\.[\w-]+)+')
PHONE = re.compile(r'(?<![\w-])\+?\(?\d{1,4}\)?(?:[ .-]\(?\d{2,4}\)?){2,4}(?![\w-])')
PHONE_Q = re.compile(r'\b(phone|mobile|cell|telephone)\b', re.I)
ISO = re.compile(r'\b\d{4}-\d{2}(-\d{2})?\b')
STRONG = re.compile(r'[$\u20ac\u00a3%]|series', re.I)
LONG_ASIDE = re.compile(r'\b(ask|check with|left for|leave (this |it )?(open |blank )?(for|to)) the (user|applicant)\b', re.I)
DATE_Q = re.compile(r'\b(date|start(ing)? (on|day)|when (can|could|will) you start)\b', re.I)


CLAIM = re.compile(r'[$\u20ac\u00a3]\s?\d[\d,.]*(?:\s?(?:million|billion|[MB]\b))?|\bSeries [A-H]\b|\b\d[\d,.]*\s?%|\b\d[\d,]*\d\b')


def lint(items, cfg, facts=''):
    out = []
    digits = lambda t: re.sub(r'(?<=\d),(?=\d)', '', t.lower())

    def said(claim, text):  # the whole number: 200 is not in 12000
        c = re.escape(re.sub(r'\s', '', digits(claim)).rstrip('.,'))
        return re.search(r'(?<!\d)' + r'\s?'.join(re.findall(r'\\?.', c)) + r'(?!\d)', text)
    say = lambda lvl, x, msg: out.append((lvl, x.get('form') or '?', (x.get('question') or x.get('id') or '?')[:90], msg))

    def contact(x, q, a):  # their own details are welcome, a wrong digit is not
        if not facts:
            return
        known, lines = facts.lower(), [re.sub(r'\D', '', ln) for ln in facts.splitlines()]
        new = [m for m in MAIL.findall(a) if not re.search(r'(?<![\w.+-])' + re.escape(m.lower()) + r'(?![\w-])', known)]
        rest = ISO.sub(' ', MAIL.sub(' ', a))
        phones = [rest] if PHONE_Q.search(q) and len(rest) < 40 else PHONE.findall(rest)
        for p in phones:
            d = re.sub(r'\D', '', p)
            if 7 <= len(d) <= 15 and not any(d.lstrip('0')[-9:] in ln for ln in lines):
                new.append(p.strip())
        if new:
            say('WARN', x, f'contact detail that is not in the profile: {", ".join(new)}. A typo, or someone else\'s?')

    for x in items:
        q, raw, opts = clean(x.get('question')), str(x.get('answer') or ''), x.get('options')
        a = clean(raw)
        if HIDDEN.search(raw):
            say('WARN', x, 'has invisible signs in it: type it again without them')
        if x.get('context'):  # notes for SmartFill's own AI: not typed into the form, but they leave this computer
            if SECRET_A.search(a):
                say('ERROR', x, 'an ID or card number: never send it')
            contact(x, q, a)
            for w in cfg['banned_phrases']:
                if re.search(rf'(?<!\w){re.escape(w)}(?!\w)', a, re.I):
                    say('ERROR', x, f'uses "{w}", which the profile rules out')
            continue
        if not q.strip():
            say('WARN', x, 'the question is not known here, so choices and secret boxes were not checked: look at this one yourself')
        if REF.fullmatch(a.strip()):
            if SECRET_Q.search(q):
                say('ERROR', x, 'a secret or an ID number: only the person types this')
            continue
        if a.lstrip().startswith('='):
            say('ERROR', x, 'starts with "=" but names no other answer, so it would be typed as it is')
        if not a.strip():
            say('ERROR', x, 'empty answer: leave the question out')
            continue
        if NOTE.search(a) or (len(a) < 60 and ASIDE.search(a)):
            hit = (NOTE.search(a) or ASIDE.search(a))[0]
            say('ERROR', x, f'reads like a note ({hit[:40]!r}), and it would be typed into the form: {a[:80]!r}')
        elif LONG_ASIDE.search(a):
            say('WARN', x, 'may hold a note to yourself: read it')
        if SECRET_Q.search(q) or SECRET_A.search(a):
            say('ERROR', x, 'a secret or an ID number: only the person types this')
        else:
            contact(x, q, a)
        if CONTROL.match(q.strip()):
            say('ERROR', x, 'the question has no text, only the name of the box: do not guess')
        if opts and a not in opts:
            near = [o for o in opts if o.strip().lower() == a.strip().lower()]
            if near:
                say('WARN', x, f'choice is written differently: use {near[0]!r}')
            elif not (a.lower() in ('true', 'false') and (len(opts) == 1 or {o.strip().lower() for o in opts} <= {'true', 'false', 'yes', 'no'})) \
                    and not any(all(p.strip() in opts for p in re.split(sep, a)) for sep in (r'[;\n]', r'[;,\n]')):
                say('ERROR', x, f'{a[:50]!r} is not one of the choices')
        if DATE_Q.search(q) and re.search(r'\d{1,2}/\d{1,2}/\d{2,4}', a) and not opts:
            say('WARN', x, 'date is not YYYY-MM-DD')
        if SELF.search(q):
            say('WARN', x, 'self-identification: only from what the person saved for this, never inferred')
        if LEGAL.search(q):
            say('WARN', x, 'a signature or legal statement: the person decides')
        for w in cfg['banned_phrases']:
            if re.search(rf'(?<!\w){re.escape(w)}(?!\w)', a, re.I):
                say('ERROR', x, f'uses "{w}", which the profile rules out')
        for w in cfg['one_line_topics']:
            if re.search(re.escape(w), a, re.I) and len(re.findall(r'(?<!\bDr)(?<!\bMr)(?<!\bMs)(?<!\bMrs)(?<!\bSt)(?<!\b[A-Z])[.!?](\s|$)', a[re.search(re.escape(w), a, re.I).start():])) > 1:
                say('WARN', x, f'more than one line on "{w}"')
        if facts and len(a) >= 25:
            text = digits(f'{facts}\n{x.get("page") or ""}\n{q}')
            new = [c for c in dict.fromkeys(CLAIM.findall(a)) if (len(a) >= 80 or STRONG.search(c)) and not said(c, text)]
            if new:
                say('WARN', x, f'not in the profile or the posting text: {", ".join(new)}. Where does it come from?')
        if '\u2014' in a or '\u2013' in a:
            say('WARN', x, 'long dash: many people read it as AI writing')
    long = [x for x in items if len(str(x.get('answer') or '')) >= 120]
    for i, x in enumerate(long):
        for y in long[:i]:
            if x.get('form') == y.get('form') and x.get('question') == y.get('question'):
                continue  # a corrected answer, the last one counts
            a, b = str(x['answer']), str(y['answer'])
            other = x.get('form') != y.get('form')
            m = SequenceMatcher(None, a[:3000], b[:3000], autojunk=False)
            if other and m.real_quick_ratio() > 0.8 and m.quick_ratio() > 0.8 and m.ratio() > 0.8:
                say('ERROR', x, f'nearly the same text as for {y.get("form")}')
            elif re.split(r'(?<=[.!?])\s', a)[0].lower() == re.split(r'(?<=[.!?])\s', b)[0].lower():
                say('WARN', x, f'opens with the same sentence as {y.get("form")}')
    return out


def last_only(items):
    """The last answer to a question is the one on the form."""
    seen = {}
    for i, x in enumerate(items):
        seen[(x.get('form'), x.get('id') or x.get('question') or i)] = x
    return list(seen.values())


def from_transcript(path):
    qs, out = {}, []

    def walk(o, form, text=''):
        if isinstance(o, list):
            for v in o:
                walk(v, form, text)
        elif isinstance(o, dict):
            text = o.get('untrusted_page_text') or text
            page = o.get('page') if isinstance(o.get('page'), dict) else {}
            form = page.get('title') or o.get('company') or o.get('url') or form
            if o.get('id') and o.get('question'):
                qs[str(o['id'])] = dict(question=o['question'], options=o.get('options'), form=form, page=text)
            for v in o.values():
                walk(v, form, text)
    dec = json.JSONDecoder()
    for line in Path(path).read_text(encoding='utf-8-sig').splitlines():
        try:
            msg = json.loads(line).get('message') or {}
        except (ValueError, AttributeError):
            continue
        for c in msg.get('content') if isinstance(msg.get('content'), list) else []:
            if c.get('type') == 'tool_result':
                t = c.get('content')
                t = t if isinstance(t, str) else ''.join(p.get('text', '') for p in t or [])
                i, before = t.find('{"'), len(qs)
                while i >= 0:  # a small {"..."} can come before the real one
                    try:
                        o, n = dec.raw_decode(t[i:])
                        walk(o, None)
                        i = t.find('{"', i + n)
                    except ValueError:
                        i = t.find('{"', i + 1) if '"question"' not in t[i:i + 200] else -1
                if len(qs) == before:  # cut off in the middle
                    for m in re.finditer(r'\{"id":"([^"]+)","question":("(?:[^"\\]|\\.)*")', t):
                        qs[m[1]] = dict(question=json.loads(m[2]))
            if c.get('type') == 'tool_use' and str(c.get('name')).endswith('smartfill_set_context'):
                out.append(dict(id=f'context {len(out)}', question='Notes for the SmartFill AI', answer=(c.get('input') or {}).get('text'), form='notes', context=True))
            if c.get('type') == 'tool_use' and str(c.get('name')).endswith('fill_answers'):
                for a in (c.get('input') or {}).get('answers') or []:
                    q = qs.get(str(a.get('id')), {})
                    out.append(dict(q, id=a.get('id'), answer=a.get('answer'), form=q.get('form') or 'form ' + (re.match(r'[a-z]*', str(a.get('id')))[0] or '1')))
    return out


def main():
    utf8()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('file'), ap.add_argument('--home'), ap.add_argument('--config'), ap.add_argument('--show', action='store_true', help='also print every answer')
    a = ap.parse_args()
    if a.file.endswith('.jsonl'):
        items = from_transcript(a.file)
    else:
        items = json_list(a.file, 'answers')
    items = last_only(items)
    if a.show:
        for x in items:
            print(clean(f'{x.get("form")} | {x.get("question") or x.get("id")} => {x.get("answer")}'))
    cfg = load_config(a.config, a.home)
    roots = [Path(cfg['home'] or '.').expanduser().resolve(), SKILL.resolve()]
    for f in cfg['facts_files']:
        if not any((d / f).resolve().is_relative_to(d) for d in roots) or Path(f).is_absolute() or '..' in Path(f).parts:
            sys.exit(f'"facts_files" may only name files in the job folder or in the skill, not {f}')
    files = [d / f for f in cfg['facts_files'] for d in (Path(cfg['home'] or '.'), SKILL)]
    found = lint(items, cfg, '\n'.join(p.read_text(encoding='utf-8') for p in files if p.is_file()))
    for lvl, form, q, msg in sorted(found):
        print(f'{lvl} | {form} | {q} | {msg}')
    bad = sum(l == 'ERROR' for l, *_ in found)
    print(f'{len(items)} answers, {bad} errors, {len(found) - bad} warnings.')
    sys.exit(1 if bad or not items else 0)


if __name__ == '__main__':
    main()
