"""Checks every script with made-up people and companies. No network, nothing outside a temporary folder.
   python scripts/test_skill.py"""
import json, os, re, subprocess, sys, tempfile, unittest, zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
import openpyxl

os.environ['SMARTFILL_HOME_FILE'] = str(Path(tempfile.gettempdir()) / f'smartfill-home-test-{os.getpid()}')  # never the real one
import check_posting as C, lint_answers as L, pick_resume as P, referrals as R, sf_common as S, tracker as T

HERE = Path(__file__).resolve().parent
TODAY = date.today().isoformat()
FAM = {'northwind': 'northwind|contoso labs'}


def run(home, script, *args, ok=True):
    p = subprocess.run([sys.executable, str(HERE / f'{script}.py'), '--home', str(home), *map(str, args)], capture_output=True, text=True, encoding='utf-8')
    if ok is not None and (p.returncode == 0) != ok:
        raise AssertionError(f'{script} {args}: code {p.returncode}\n{p.stdout}\n{p.stderr}')
    return p.stdout + p.stderr


class Base(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.home = Path(self.t.name) / 'Job Search é'
        run(self.home, 'setup_home', '--name', 'Sam Example')
        conf = self.home / S.CONFIG_NAME
        d = json.loads(conf.read_text(encoding='utf-8'))
        conf.write_text(json.dumps(dict(d, company_families=FAM, tracker_pattern='Job_Tracker_{n}.xlsx', resume_rules='resume-rules.json')), encoding='utf-8')
        self.book = self.home / 'Job_Tracker_1.xlsx'

    def tearDown(self):
        S.POINTER.unlink(missing_ok=True)
        self.t.cleanup()

    def put(self, name, data):
        p = self.home / name
        p.write_text(json.dumps(data), encoding='utf-8')
        return p

    def rows(self, p=None):
        ws = openpyxl.load_workbook(p or self.book)['Applications']
        return [r for _, r in S.records(ws)]


class Setup(Base):
    def test_second_setup_changes_nothing(self):
        (self.home / 'profile.md').write_text('mine', encoding='utf-8')
        self.assertIn('nothing, it was all there', run(self.home, 'setup_home'))
        self.assertEqual((self.home / 'profile.md').read_text(encoding='utf-8'), 'mine')

    def test_a_later_chat_finds_the_folder(self):
        self.assertEqual(S.POINTER.read_text(encoding='utf-8'), str(self.home.resolve()))
        if not (S.SKILL / 'assets' / 'config.json').is_file():
            p = subprocess.run([sys.executable, str(HERE / 'tracker.py'), 'info'], capture_output=True, text=True, encoding='utf-8')
            self.assertIn('Job_Tracker_1.xlsx', p.stdout, p.stderr)

    def test_bad_home_and_bad_config(self):
        self.assertIn('home folder is not there', run(self.home / 'nope', 'tracker', 'info', ok=False))
        (self.home / S.CONFIG_NAME).write_text('{bad', encoding='utf-8')
        self.assertIn('not valid JSON', run(self.home, 'tracker', 'info', ok=False))


class Run(Base):
    def r(self, *a, ok=True):
        return run(self.home, 'run_state', *a, ok=ok)

    def test_thin_proof_and_ranges(self):
        self.r('new')
        self.assertIn('needs --proof', self.r('step', 2, 'done', '--proof', 'OK.', ok=False))
        self.assertIn('own proof', self.r('step', '3-5', 'done', '--proof', 'seen in the test', ok=False))
        self.assertIn('Say why', self.r('step', '3-5', 'blocked', ok=False))
        self.r('step', '3-5', 'blocked', '--why', 'offline')
        self.assertIn('3 steps blocked', self.r('status'))
        self.r('step', '3-4', 'pending', '--why', 'again'), self.assertIn('1 steps blocked', self.r('status')), self.r('step', '3-5', 'blocked', '--why', 'offline')
        self.r('add', '--company', 'Acme', '--role', 'Clerk', '--url', 'https://example.com/1')
        self.r('step', '6-23', 'skipped', '--why', 'test'), self.r('step', '25-36', 'blocked', '--why', 'offline')
        self.assertNotIn('NO FORM IS READY', self.r('next'))
        d = json.loads(next(self.home.glob('SmartFill Runs/*/run.json')).read_text(encoding='utf-8'))
        self.assertEqual(d['steps']['4'], {**d['steps']['4'], 'state': 'blocked', 'why': 'offline'})
        for n in (1, 2, 24):
            d['steps'][str(n)] = {'state': 'done'}
        next(self.home.glob('SmartFill Runs/*/run.json')).write_text(json.dumps(d), encoding='utf-8')
        self.assertIn('NO FORM IS READY', self.r('next'))

    def test_steps_file(self):
        steps = json.loads((S.SKILL / 'assets' / 'steps.json').read_text(encoding='utf-8'))
        self.assertEqual([s['n'] for s in steps], list(range(1, 51)))
        for s in steps:
            self.assertTrue(all(s[k].strip() for k in ('phase', 'title', 'input', 'action', 'check', 'fail')), s['n'])
            self.assertIn(s['who'], ('AI', 'Person', 'Both'))
        text = (S.SKILL / 'references' / 'steps.md').read_text(encoding='utf-8')
        self.assertTrue(all(f'### {s["n"]}. {s["title"]}\n' in text and s['action'] in text for s in steps), 'steps.md is out of date')

    def test_rules_hold(self):
        self.r('new', '--name', 'a')
        self.assertIn('needs --proof', self.r('step', 1, 'done', ok=False))
        self.assertIn('own step', self.r('step', 5, 'done', '--proof', 'seen in the test', ok=False))
        self.assertIn('nothing may be filled', self.r('step', 28, 'done', '--proof', 'seen in the test', ok=False))
        self.assertIn('cannot be skipped', self.r('step', 24, 'skipped', '--why', 'x', ok=False))
        self.assertIn('No form is marked approved', self.r('step', 24, 'done', '--by', 'person', '--proof', 'yes', ok=False))
        self.r('add', '--company', 'Fabrikam', '--role', 'Test Intern', '--url', 'https://jobs.lever.co/fabrikam/1?utm_source=x')
        self.assertIn('Already listed', self.r('add', '--company', 'Fabrikam', '--role', 'Test', '--url', 'https://jobs.lever.co/fabrikam/1/'))
        self.assertIn('CHECK', self.r('add', '--company', 'Fabrikam Inc', '--role', 'Test Engineering Intern 2027', '--url', 'https://jobs.lever.co/fabrikam/2'))
        self.assertIn('not vetted', self.r('set', 1, 'approved', '--by', 'person', '--proof', 'yes', ok=False))
        self.r('set', 1, 'vetted')
        self.assertIn('Only the person', self.r('set', 1, 'approved', '--by', 'claude', '--proof', 'yes', ok=False))
        self.assertIn('no yes', self.r('set', 1, 'filled', '--proof', '9 of 9', ok=False))
        self.r('set', 1, 'approved', '--by', 'person', '--proof', 'yes, 1')
        self.r('set', 1, 'opened')  # moving on does not lose the yes
        self.r('step', 24, 'done', '--by', 'person', '--proof', 'yes, 1')
        self.r('set', 1, 'filled', '--proof', '9 of 10 read back', '--open', 'Location; Transcript')
        self.assertIn('Check the form first', self.r('set', 1, 'ready', ok=False))
        self.r('set', 1, 'checked', '--proof', 'read back')
        self.assertIn('Transcript', self.r('set', 1, 'ready', ok=False))
        self.assertIn('only with --proof', self.r('set', 1, 'ready', '--open', '', ok=False))
        self.r('set', 1, 'ready', '--open', '', '--proof', 'Location shows Springfield, transcript attached')
        self.assertIn('not a submitted one', self.r('set', 1, 'submitted', ok=False))
        self.assertIn('--by email', self.r('set', 1, 'confirmed', '--by', 'person', '--proof', 'seen in the test', ok=False))
        self.r('set', 1, 'submitted', '--by', 'person', '--proof', 'sent 1')
        self.r('set', 1, 'confirmed', '--by', 'email', '--proof', 'jobs@fabrikam.example, Thank you, today')
        self.assertIn('1 confirmed', self.r('status'))
        self.assertIn('needs vetting and a new yes', self.r('set', 1, '--url', 'https://jobs.lever.co/fabrikam/3'))
        self.assertIn('no yes', self.r('set', 1, 'opened', ok=False))

    def test_no_way_around_the_yes(self):
        self.r('new')
        for n in (1, 2):
            self.r('add', '--company', f'Co{n} Bakery', '--role', 'Clerk', '--url', f'https://example.com/{n}')
        for n in (25, 37, 38, 39):
            self.assertIn('Step 24', self.r('step', n, 'done', '--by', 'person', '--proof', 'handed over', ok=False))
        self.r('set', 1, 'vetted')
        for p in (' ', 'ok'):
            self.r('set', 1, 'approved', '--by', 'person', '--proof', p, ok=False)
            self.r('set', 2, 'submitted', '--by', 'person', '--proof', p, '--why', 'by hand', ok=False)
            self.r('set', 2, 'confirmed', '--by', 'email', '--proof', p, '--why', 'by hand', ok=False)
        self.assertIn('never filled it', self.r('set', 2, 'submitted', '--by', 'person', '--proof', 'I sent 2', ok=False))
        self.assertIn('never filled it', self.r('set', 2, 'confirmed', '--by', 'email', '--proof', 'hr@co2.example, Thank you', ok=False))
        self.r('set', 1, 'approved', '--by', 'person', '--proof', 'yes, 1')
        self.r('step', 24, 'done', '--by', 'person', '--proof', 'yes, 1')
        self.assertIn('needs --proof', self.r('set', 1, 'filled', '--proof', '   ', ok=False))
        self.r('set', 2, 'skipped', '--why', 'closed')
        self.assertIn('not vetted', self.r('set', 2, 'approved', '--by', 'person', '--proof', 'yes, 2', ok=False))
        self.r('set', 1, '--url', 'https://example.com/9')
        self.assertIn('any more', self.r('step', 27, 'done', '--proof', 'read the form', ok=False))
        self.r('set', 2, 'submitted', '--by', 'person', '--proof', 'I sent 2', '--why', 'filled by hand')
        self.assertIn('hides its real site', self.r('add', '--company', 'X', '--role', 'Y', '--url', 'https://jobs.lever.co@evil.example/a/1', ok=False))

    def test_damage_does_not_bring_back_a_yes(self):
        self.r('new'), self.r('add', '--company', 'Acme', '--role', 'Clerk', '--url', 'https://example.com/1')
        self.r('set', 1, 'vetted'), self.r('set', 1, 'approved', '--by', 'person', '--proof', 'yes, 1')
        self.r('step', 24, 'done', '--by', 'person', '--proof', 'yes, 1'), self.r('set', 1, '--url', 'https://example.com/2')
        f = next(self.home.glob('SmartFill Runs/*/run.json'))
        for broken in ('{"half', '[]', '{}'):
            f.write_text(broken, encoding='utf-8')
            self.assertIn('Ask the person again', self.r('step', 1, 'done', '--proof', 'seen in the test'))
            self.assertIn('no yes', self.r('set', 1, 'opened', ok=False))
        self.r('set', 1, 'approved', '--by', 'person', '--proof', 'yes, 1 again')
        self.r('set', 1, 'filled', '--proof', '9 of 9 read back'), self.r('step', 1, 'done', '--proof', 'seen in the test')
        f.write_text('{"half', encoding='utf-8')
        self.assertIn('is filled', self.r('set', 1, 'approved', '--by', 'person', '--proof', 'yes, still 1'))  # the filling is not lost
        self.r('set', 1, 'checked', '--proof', 'read back')

    def test_the_batch_after_the_first_form(self):
        self.r('new')
        for n in (1, 2):
            self.r('add', '--company', f'Co{n} Bakery', '--role', 'Clerk', '--url', f'https://example.com/{n}')
            self.r('set', n, 'vetted'), self.r('set', n, 'approved', '--by', 'person', '--proof', 'yes, both')
        self.r('set', 1, 'filled', '--proof', '9 of 9 read back')
        for n in range(1, 37):
            self.r('step', n, 'done', '--by', 'person', '--proof', 'seen in the test')
        self.assertIn('NOT FILLED YET: 1 approved form(s): 2.', self.r('next'))
        self.r('step', '26-36', 'pending', '--why', 'next batch')
        self.assertIn('NEXT step 26', self.r('next'))

    def test_addresses_states_and_export(self):
        self.r('new')
        add = lambda u, ok=True: self.r('add', '--company', 'Acme', '--role', 'Clerk', '--url', u, ok=ok)
        add('https://co.example/apply?posting=111&utm_source=x')
        self.assertIn('2: Acme', add('https://co.example/apply?posting=222'))
        self.assertIn('Already listed as number 1', add('https://co.example/apply?gh_src=a&posting=111'))
        self.assertIn('3: Acme', add('https://co.example/Jobs/AbCd?id=1&job=2')), self.assertIn('4: Acme', add('https://co.example/Jobs/abcd?id=1&job=2'))
        self.assertIn('Already listed', add('https://co.example/Jobs/AbCd?job=2&id=1'))
        self.assertIn('no job link has', add('https://co.example/a)[CLICK](https://evil.example)', ok=False))
        self.assertIn('unusual letters', add('https://jobs.l\u0435ver.co/acme/1'))
        self.r('set', 1, 'vetted'), self.r('set', 1, 'approved', '--by', 'person', '--proof', 'yes, 1')
        self.r('set', 1, '--url', 'https://co.example/apply?posting=111&ref=mail'), self.r('set', 1, 'opened')
        self.assertIn('new yes', self.r('set', 1, '--url', 'http://co.example/apply?posting=111'))
        self.assertIn('needs --proof', self.r('step', 1, 'done', '--proof', 'x y', ok=False))
        self.assertIn('backwards', self.r('step', '5-3', 'blocked', '--why', 'x', ok=False))
        self.r('add', '--file', self.put('p.json', dict(apps=[dict(company='Beta', role='Cook', url='https://b.example/1')])))
        self.assertIn('must hold a list', self.r('add', '--file', self.put('q.json', dict(jobs=[])), ok=False))
        self.r('set', 2, 'submitted', '--by', 'person', '--proof', 'I sent 2', '--why', 'filled by hand')
        self.assertIn('already', self.r('set', 2, 'filled', '--proof', '9 of 9', ok=False))
        self.r('export', '--file', self.home / 'submitted.json')
        self.assertIn('1 row(s)', run(self.home, 'tracker', 'add', '--file', self.home / 'submitted.json'))
        self.assertEqual([(r['company'], str(r['applied'])[:10]) for r in self.rows()], [('Acme', TODAY)])

    def test_bom_and_a_folder_that_is_no_run(self):
        self.r('new', '--name', 'mine')
        f = next(self.home.glob('SmartFill Runs/*/run.json'))
        f.write_bytes(b'\xef\xbb\xbf' + f.read_bytes().replace(b'mine', b'edited'))
        (self.home / 'SmartFill Runs' / '9999-other').mkdir()
        (self.home / 'SmartFill Runs' / '9999-other' / 'run.json').write_text(json.dumps(dict(name='other', steps={}, apps=[])), encoding='utf-8')
        out = self.r('status')
        self.assertIn('"edited"', out), self.assertNotIn('damaged', out)

    def test_lock(self):
        p = self.home / 'x.json'
        with S.Lock(p) as one:
            (self.home / 'x.lock').write_text('somebody else')
        self.assertTrue((self.home / 'x.lock').exists())  # only its own lock is taken away

    def test_resume_after_a_break_and_damage(self):
        self.r('new', '--name', 'first')
        self.r('step', 1, 'done', '--proof', 'seen in the test')
        self.assertIn('NEXT step 2', self.r('next'))
        self.assertIn('still open', self.r('new', '--name', 'second'))
        self.r('step', 2, 'blocked', '--why', 'waiting')
        out = self.r('next')
        self.assertIn('BLOCKED step 2', out)
        self.assertIn('NEXT step 3', out)
        f = next((self.home / 'SmartFill Runs').glob('*/run.json'))
        f.write_text('{"half', encoding='utf-8')
        self.assertIn('damaged', self.r('step', 3, 'done', '--proof', 'seen in the test'))
        self.assertIn('NEXT step', self.r('next'))
        self.assertIn('not settled', self.r('close', ok=False))
        self.r('close', '--why', 'stopped')
        self.assertIn('No open run', self.r('next', ok=False))

    def test_whole_run_and_ten_runs_a_day(self):
        self.r('new')
        self.r('add', '--company', 'A B', '--role', 'X', '--url', 'https://a.example/jobs/1')
        self.r('set', 1, 'vetted')
        self.r('set', 1, 'approved', '--by', 'person', '--proof', 'yes')
        for n in range(1, 50):
            self.r('step', n, 'done', '--by', 'person', '--proof', 'seen in the test')
        self.assertIn('Closed', self.r('close'))
        for k in range(2, 11):
            self.r('new', '--another')
        self.assertIn(f'{TODAY}-10', self.r('status'))


class Tracker(Base):
    def test_init_add_check_confirm(self):
        subs = [dict(company='Fabrikam', role='Test Engineering Intern', url='https://jobs.lever.co/fabrikam/aaaa1111-1', applied=TODAY, job_id='88123'),
                dict(company='Fabrikam', role='Design Intern', url='https://jobs.lever.co/fabrikam/2', applied=TODAY),
                dict(company='Tailspin', role='Lab Assistant', url='https://t.example/9', applied=TODAY, state='filled')]
        out = run(self.home, 'tracker', 'add', '--file', self.put('s.json', subs))
        self.assertIn('2 row(s)', out)
        self.assertIn('only filled, not submitted', out)
        self.assertIn('already in the tracker', run(self.home, 'tracker', 'add', '--file', self.home / 's.json'))
        self.assertEqual(len(self.rows()), 2)
        got = json.loads(run(self.home, 'tracker', 'check', '--file', self.put('p.json', {'postings': [
            dict(company='Fabrikam Inc.', role='Anything', url='https://boards.example/jobs/88123'),
            dict(company='Fabrikam', role='Test Intern 2027', url='https://x.example/1'),
            dict(company='Fabrikam', role='Finance Analyst', url='https://x.example/2'),
            dict(company='Fabrikam Foods', role='Test Intern', url='https://x.example/3')]})))
        self.assertEqual([g['verdict'] for g in got], ['same posting', 'similar role', 'company before', 'new'])
        mails = self.put('m.json', [dict(company='Fabrikam', role='Design Intern', date=TODAY)])
        self.assertIn('Dry run', run(self.home, 'tracker', 'confirm', '--file', mails, '--dry-run'))
        self.assertEqual([r['confirmation'] for r in self.rows()], ['Not found', 'Not found'])
        run(self.home, 'tracker', 'confirm', '--file', mails)
        self.assertEqual([r['confirmation'] for r in self.rows()], ['Not found', 'Yes'])

    def test_match_by_count_only_when_it_adds_up(self):
        run(self.home, 'tracker', 'add', '--file', self.put('s.json', [dict(company='Fabrikam', role=f'{w} Intern', url=f'https://f.example/{w}', applied=TODAY) for w in ('Optics', 'Resin', 'Print')]))
        two = self.put('m.json', [dict(company='Fabrikam', date=TODAY), dict(company='Fabrikam', date=TODAY)])
        self.assertIn('2 email(s) for 3 open row(s)', run(self.home, 'tracker', 'confirm', '--file', two))
        self.assertEqual({r['confirmation'] for r in self.rows()}, {'Not found'})
        three = self.put('m.json', [dict(company='Fabrikam', date=TODAY)] * 3)
        self.assertIn('by count', run(self.home, 'tracker', 'confirm', '--file', three))
        self.assertEqual({r['confirmation'] for r in self.rows()}, {'Yes'})
        self.assertIn('Nothing to change', run(self.home, 'tracker', 'confirm', '--file', three))

    def test_other_emails(self):
        run(self.home, 'tracker', 'add', '--file', self.put('s.json', [dict(company='Fabrikam', role='Optics Intern', url='https://f.example/1', applied=TODAY),
                                                                     dict(company='Tailspin', role='Lab Assistant', url='https://t.example/1', applied=TODAY)]))
        out = run(self.home, 'tracker', 'confirm', '--file', self.put('m.json', [dict(company='Fabrikam', role='Optics Intern', date=TODAY, kind='rejected'),
                  dict(company='Tailspin', date=TODAY, kind='interview'), dict(company='Woodgrove', date=TODAY)]))
        self.assertIn('not in the tracker', out)
        a, b = self.rows()
        self.assertEqual((a['status'], b['status']), ('Rejected', 'Interview'))
        run(self.home, 'tracker', 'confirm', '--file', self.put('m.json', [dict(company='Fabrikam', role='Optics Intern', date=TODAY)]))
        self.assertEqual(self.rows()[0]['status'], 'Rejected')  # a late receipt does not reopen it
        self.assertIn('Actions: 1', run(self.home, 'tracker', 'due'))
        self.assertIn('Unknown kind', run(self.home, 'tracker', 'confirm', '--file', self.put('m.json', [dict(company='Fabrikam', date=TODAY, kind='maybe')]), ok=False))
        self.assertIn('needs a date', run(self.home, 'tracker', 'confirm', '--file', self.put('m.json', [dict(company='Fabrikam', date='yesterday')]), ok=False))

    def test_nothing_vanishes(self):
        run(self.home, 'tracker', 'add', '--file', self.put('s.json', [dict(company='Fabrikam', role='Optics Intern', url='https://f.example/1', applied=TODAY), dict(company='Tailspin', role='Lab Assistant', url='https://t.example/1', applied=TODAY)]))
        go = lambda *m: run(self.home, 'tracker', 'confirm', '--file', self.put('m.json', list(m)))
        go(dict(company='Fabrikam', role='Optics Intern', date=TODAY, kind='rejected'))
        self.assertIn('Applied again?', go(dict(company='Fabrikam', role='Optics Intern', date=TODAY)))
        self.assertIn('not finished', go(dict(company='Fabrikam', date=TODAY, kind='unfinished')))
        go(dict(company='Tailspin', role='Lab Assistant', date=TODAY, kind='interview', by='2027-01-09'))
        self.assertIn('  2027-01-09  Tailspin', run(self.home, 'tracker', 'due'))

    def test_home_after_the_command(self):
        p = subprocess.run([sys.executable, str(HERE / 'tracker.py'), 'info', '--home', str(self.home)], capture_output=True, text=True, encoding='utf-8')
        self.assertIn('Job_Tracker_1.xlsx', p.stdout)

    def test_someone_elses_layout_and_formulas(self):
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = 'My jobs'
        ws.append(['Status', 'Employer', 'Job Title', 'Applied On', 'URL', 'Follow-Up By', 'Confirmation'])
        ws.append(['Applied', 'Tailspin', 'Clerk', None, 'https://t.example/5', '=D2+14', 'Yes'])
        wb.create_sheet('Keep me')['A1'] = 'untouched'
        p = self.home / 'Job_Tracker_7.xlsx'
        wb.save(p)
        self.assertIn('Not found: job_id, notes', run(self.home, 'tracker', 'info'))
        self.assertIn('Job_Tracker_8.xlsx', run(self.home, 'tracker', 'bump'))
        run(self.home, 'tracker', 'add', '--file', self.put('s.json', [dict(company='Fabrikam', role='Baker', url='https://f.example/1', applied='2026-01-05')]))
        new = self.home / 'Job_Tracker_8.xlsx'
        w = openpyxl.load_workbook(new)['My jobs']
        self.assertEqual((w['B3'].value, w['A3'].value, w['F3'].value, w['D3'].value.date().isoformat()), ('Fabrikam', 'Applied', '=D3+14', '2026-01-05'))
        out = run(self.home, 'tracker', 'compare', p, new)
        self.assertIn('row 3', out)
        self.assertNotIn('row 2', out)
        self.assertNotIn('Keep me', out)

    def confirm(self, apps, mails):
        """apps: (company, role, job id, applied). Gives back what was confirmed, by role, and the output."""
        wb = openpyxl.load_workbook(self.book)
        ws = wb['Applications']
        c = S.columns(ws)
        for r, (co, role, jid, when) in enumerate(apps, 2):
            for k, v in dict(company=co, role=role, job_id=jid, applied=when and date.fromisoformat(when), status='Applied', confirmation='Not found').items():
                ws.cell(r, c[k]).value = v
        wb.save(self.book)
        out = run(self.home, 'tracker', 'confirm', '--file', self.put('m.json', mails))
        return {r['role']: r['confirmation'] for r in self.rows()}, out

    def test_blank_and_repeated_job_ids(self):
        apps = [('Acme', 'Baker', None, '2026-12-01'), ('Acme', 'Clerk', None, '2026-12-01'), ('Beta', 'One', 'D-1', '2026-12-01'), ('Beta', 'Two', 'D-1', '2026-12-01')]
        got, out = self.confirm(apps, [dict(company='Acme', job_id='  ', date='2026-12-05'), dict(company='Beta', job_id='D-1', date='2026-12-05')])
        self.assertEqual(set(got.values()), {'Not found'})
        self.assertIn('2 rows have this job id: row 4, row 5', out)
        run(self.home, 'tracker', 'confirm', '--file', self.put('m.json', [dict(company='Beta', job_id='d-1 ', role='Two', date='2026-12-05')]))
        self.assertEqual([r['confirmation'] for r in self.rows()], ['Not found'] * 3 + ['Yes'])

    def test_count_goes_by_the_day_applied(self):
        apps = [('Gamma', 'Late', None, '2026-12-20'), ('Gamma', 'Early', None, '2026-12-01')]
        _, out = self.confirm(apps, [dict(company='Gamma', date='2026-12-21'), dict(company='Gamma', date='2026-12-02')])
        self.assertIn('Late: confirmed 2026-12-21', out)
        self.assertIn('Early: confirmed 2026-12-02', out)
        got, out = self.confirm(apps, [dict(company='Gamma', date='2026-12-20'), dict(company='Gamma', date='2026-12-03')])
        self.assertEqual(set(got.values()), {'Yes'})
        self.tearDown(), self.setUp()
        got, out = self.confirm(apps[:1] + [('Gamma', 'Mid', None, '2026-12-10')], [dict(company='Gamma', date='2026-12-05'), dict(company='Gamma', date='2026-12-21')])
        self.assertEqual(set(got.values()), {'Not found'})
        self.assertIn('older than the application', out)

    def test_an_email_older_than_the_application_is_not_certain(self):
        apps = [('Beta', 'Design Intern', 'D-77', '2026-12-24')]
        for how in (dict(role='Design Intern', job_id=''), dict(job_id='D-77'), {}):
            for kind in ('confirmed', 'rejected'):
                got, out = self.confirm(apps, [dict(company='Beta', date='2026-12-01', kind=kind, **how)])
                self.assertEqual((got, self.rows()[0]['status']), ({'Design Intern': 'Not found'}, 'Applied'), (how, kind))
                self.assertRegex(out, r'Not certain[\s\S]*was applied (2026-12-24, )?after this email')
            got, _ = self.confirm(apps, [dict(company='Beta', date='2026-12-23', **how)])  # the day before: time zones
            self.assertEqual(got, {'Design Intern': 'Yes'}, how)

    def test_a_row_without_a_company_is_kept_and_text_is_never_a_formula(self):
        run(self.home, 'tracker', 'add', '--file', self.put('s.json', [dict(company='Fabrikam', role='=1+1', url='https://f.example/1', applied=TODAY, note='=WEBSERVICE("http://e.example")')]))
        wb = openpyxl.load_workbook(self.book)
        c = S.columns(wb['Applications'])
        self.assertEqual((wb['Applications'].cell(2, c['role']).value, wb['Applications'].cell(2, c['role']).data_type, wb['Applications'].cell(2, c['notes']).data_type), ('=1+1', 's', 's'))
        wb['Applications'].cell(3, c['notes']).value = 'DO NOT LOSE ME'
        wb.save(self.book)
        run(self.home, 'tracker', 'add', '--file', self.put('s.json', [dict(company='Tailspin', role='Baker', url='https://t.example/1', applied=TODAY)]))
        run(self.home, 'tracker', 'confirm', '--file', self.put('m.json', [dict(company='Fabrikam', date=TODAY)]))
        ws = openpyxl.load_workbook(self.book)['Applications']
        self.assertEqual((ws.cell(3, c['company']).value, ws.cell(3, c['notes']).value, ws.cell(4, c['company']).value), (None, 'DO NOT LOSE ME', 'Tailspin'))
        self.assertFalse([x.coordinate for r in (2, 4) for x in ws[r] if x.data_type == 'f' and x.column in (c['role'], c['notes'], c['company'])])

    def test_dates_names_and_locks(self):
        self.assertEqual([str(T.day(v)) for v in ('12/28/2026', '28/12/2026', '28.12.2026', 46381, '03/04/2026', '2026-12-28 10:00')], ['2026-12-28'] * 3 + ['2026-12-25', 'None', '2026-12-28'])
        wb = openpyxl.load_workbook(self.book)
        ws, c = wb['Applications'], S.columns(wb['Applications'])
        for k, v in dict(company='Acme', role='Clerk', status='Applied', applied=date.today() - timedelta(days=20), deadline='03/04/2027', follow_up='=H2+30', confirmation='Yes').items():
            ws.cell(2, c[k]).value = v
        wb['To Apply']['A1'] = 'Firm'
        wb.save(self.book)
        out = run(self.home, 'tracker', 'due')
        self.assertIn('Follow ups: none', out), self.assertIn("deadline '03/04/2027'", out), self.assertIn('no Company column', out)
        (self.home / 'Job_Tracker_99.xlsx').mkdir()
        self.assertIn('Job_Tracker_1.xlsx', run(self.home, 'tracker', 'info'))
        (self.home / 'mine.xlsx').write_bytes(self.book.read_bytes())
        self.assertIn('no number in its name', run(self.home, 'tracker', '--tracker', self.home / 'mine.xlsx', 'bump', ok=False))
        empty = self.home / 'empty.json'
        empty.write_text('')
        self.assertIn('not valid JSON', run(self.home, 'tracker', 'add', '--file', empty, ok=False))
        conf = self.home / S.CONFIG_NAME
        old = conf.read_text(encoding='utf-8')
        for pat in ('../out_{n}.xlsx', 'Mine.xlsx'):
            conf.write_text(json.dumps(dict(json.loads(old), tracker_pattern=pat)), encoding='utf-8')
            self.assertIn('must be a file name', run(self.home, 'tracker', 'bump', ok=False))

    @unittest.skipUnless(os.name == 'nt', 'Windows locks')
    def test_open_in_excel(self):
        import msvcrt
        with open(self.book, 'r+b') as f:
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            out = run(self.home, 'tracker', 'add', '--file', self.put('s.json', [dict(company='Acme', role='Clerk', applied=TODAY)]), ok=False)
            f.seek(0), msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        self.assertIn('open in Excel', out), self.assertNotIn('Traceback', out)

    def test_many_chats_at_once_lose_nothing(self):
        files = [self.put(f's{i}.json', [dict(company=f'Shop {w}', role='Clerk', url=f'https://s.example/{i}', applied=TODAY)]) for i, w in enumerate(('Ant', 'Bee', 'Cow', 'Dog'))]
        with ThreadPoolExecutor(4) as pool:
            out = list(pool.map(lambda f: run(self.home, 'tracker', 'add', '--file', f, ok=None), files))
        self.assertEqual(len(self.rows()), sum('saved, 1 row' in o for o in out), out)
        self.assertTrue(all('saved, 1 row' in o or 'Try again' in o for o in out), out)

    def test_an_email_counts_once(self):
        mail = self.put('m.json', [dict(company='Acme', role='Clerk', date=TODAY, key='k1')])
        run(self.home, 'tracker', 'add', '--file', self.put('s.json', [dict(company='Acme', role='Clerk', url='https://a.example/1', applied=TODAY)]))
        run(self.home, 'tracker', 'confirm', '--file', mail, '--dry-run')
        self.assertFalse((self.home / 'tracker-backups' / 'emails-seen.json').exists())
        run(self.home, 'tracker', 'confirm', '--file', mail)
        self.assertEqual(json.loads((self.home / 'tracker-backups' / 'emails-seen.json').read_text(encoding='utf-8')), ['k1'])

    def test_due(self):
        soon, late = (date.today() + timedelta(days=3)).isoformat(), (date.today() + timedelta(days=60)).isoformat()
        wb = openpyxl.load_workbook(self.book)
        for co, d in (('Soon Lab', soon), ('Late Lab', late)):
            wb['To Apply'].append([co, 'Research', None, None, None, None, None, 'Open', None, None, 'No', d])
        wb.save(self.book)
        run(self.home, 'tracker', 'add', '--file', self.put('s.json', [dict(company='Old Co', role='Clerk', url='https://o.example', applied=(date.today() - timedelta(days=20)).isoformat())]))
        out = run(self.home, 'tracker', 'due')
        self.assertIn('Soon Lab', out)
        self.assertNotIn('Late Lab', out)
        self.assertIn('Follow ups: 1', out)
        self.assertIn('No confirmation after 2 days: 1', out)


class Resume(unittest.TestCase):
    D = dict(root=Path('r'), file='Me.pdf', skip=['phd'], fallback='G', rows=[dict(id='T', words='test'), dict(id='M', words='manufactur|process'), dict(id='G', words='')])

    def test_pick(self):
        p = lambda t, x='': P.pick(self.D, t, x)
        self.assertEqual(p('Manufacturing Test Intern')['resume'], 'T')
        self.assertEqual(p('Manufacturing Test Intern', 'manufacturing process, manufacturing')['resume'], 'M')
        self.assertEqual((p('Barista')['resume'], p('Barista')['why']), ('G', 'nothing fits, general one'))
        self.assertIn('phd', p('PhD Test Intern')['ask_first'])
        self.assertEqual(p('Latest Trends Writer')['resume'], 'G')  # "test" inside a word does not count
        self.assertEqual(p('Process Engineer')['resume'], 'M')


class ResumeCheck(Base):
    def test_odd_words_and_mistakes(self):
        (self.home / 'resumes' / 'Resume.pdf').write_bytes(b'%PDF')
        d = dict(root='resumes', file='Resume.pdf', fallback='General', rows=[dict(id='Net', words=r'\.NET|C\+\+', file='Resume.pdf'), dict(id='General', words='', file='Resume.pdf')])
        self.put('resume-rules.json', d)
        self.assertIn('"resume": "Net"', run(self.home, 'pick_resume', '.NET Developer'))
        self.put('resume-rules.json', dict(d, fallback='Nope')), self.assertIn('no row has that id', run(self.home, 'pick_resume', '--check', ok=False))
        self.put('resume-rules.json', dict(d, rows=[dict(id='Net', words='C++', file='Resume.pdf'), d['rows'][1]]))
        self.assertIn('"resume": "Net"', run(self.home, 'pick_resume', 'C++ Developer')), self.assertIn('"resume": "General"', run(self.home, 'pick_resume', 'Cook'))
        self.put('resume-rules.json', dict(d, rows=[dict(id='Net', words='(net')])), self.assertIn('not a valid pattern', run(self.home, 'pick_resume', 'Cook', ok=False))

    def test_check(self):
        self.assertIn('MISSING', run(self.home, 'pick_resume', '--check', ok=False))
        (self.home / 'resumes' / 'Resume.pdf').write_bytes(b'%PDF')
        run(self.home, 'pick_resume', '--check')
        d = json.loads((self.home / 'resume-rules.json').read_text(encoding='utf-8'))
        d['rows'].insert(0, dict(id='Engines', words='engine', file='Resume.pdf'))
        self.put('resume-rules.json', dict(d, examples={'Mechanical Engineering Intern': 'General'}))
        self.assertIn('should be General', run(self.home, 'pick_resume', '--check', ok=False))


class Posting(unittest.TestCase):
    def test_systems(self):
        for u, n in (('https://acme.wd5.myworkdayjobs.com/x/job/1', 'workday'), ('https://careers-acme.icims.com/jobs/1', 'icims'), ('https://acme.taleo.net/x', 'taleo'),
                     ('https://acme.example/careers?gh_jid=123456', 'greenhouse'), ('https://acme.example/apply', "the company's own form")):
            self.assertEqual(C.system(u), n)

    def test_fake_addresses(self):
        for u in ('https://evilgreenhouse.io/acme/jobs/1', 'https://lever.co.evil.example/acme/1', 'https://jobs.lever.co@evil.example/acme/1', 'https://ashbyhq.com.evil.example/acme/1',
                  'https://smartrecruiters.com.evil.example/acme/123456', 'javascript:alert(1)'):
            self.assertEqual(C.look(u, get=lambda _: self.fail('asked the public list about ' + u))['state'], 'do not use', u)
        for u in ('https://clever.com/jobs/1', 'https://acme.example/careers?gh_jid=1', 'https://www.greenhouse.io/acme/jobs/1'):
            self.assertEqual(C.look(u, get=lambda _: self.fail(u))['state'], 'open the page', u)
        for u in ('https://BOARDS.greenhouse.io/acme/jobs/1', 'https://job-boards.eu.greenhouse.io/acme/jobs/1', 'https://jobs.eu.lever.co/acme/1', 'https://jobs.smartrecruiters.com/Acme/123456-x'):
            self.assertEqual(C.look(u, get=lambda _: dict(title='Real'))['state'], 'listed', u)

    def test_hidden_text_and_broken_lists(self):
        body = '<p>GPA of 3.0.</p><div style="display:none">US citizen required.</div><!-- <p>Must hold a clearance.</p> --><p>Authorized to \u202ework here.</p>'
        for text in (body, body.replace('<', '&lt;').replace('>', '&gt;')):
            got = C.hard_rules(text)
            self.assertEqual(sorted(got), ['grades', 'work permission'], text)
            self.assertNotIn('\u202e', str(got))
        self.assertEqual(C.look('https://jobs.ashbyhq.com/acme/a', get=lambda _: dict(jobs=None))['state'], 'not listed')
        self.assertEqual(C.look('https://jobs.smartrecruiters.com/Acme/123456', get=lambda _: dict(name='T', jobAd=dict(sections=['bad'])))['state'], 'open the page')

    def test_look(self):
        body = '&lt;p&gt;Must be a rising junior. Ask us. We do not offer visa sponsorship.&lt;/p&gt;&lt;p&gt;Company sponsored lunch.&lt;/p&gt;'
        g = C.look('https://job-boards.greenhouse.io/acme/jobs/123', get=lambda u: dict(title='Intern', location=dict(name='Here'), content=body))
        self.assertEqual((g['state'], g['title']), ('listed', 'Intern'))
        self.assertIn('Must be a rising junior.', g['rules']['class year'])
        self.assertEqual(g['rules']['work permission'], ['We do not offer visa sponsorship.'])
        self.assertEqual(C.look('https://jobs.lever.co/acme/x', get=lambda u: None)['state'], 'not listed')
        calls = []
        board = lambda u: calls.append(u) or dict(jobs=[dict(id='a', title='A', descriptionHtml='GPA of 3.0')])
        cache = {}
        self.assertEqual(C.look('https://jobs.ashbyhq.com/acme/a/application', get=board, boards=cache)['rules'], {'grades': ['GPA of 3.0']})
        self.assertEqual(C.look('https://jobs.ashbyhq.com/acme/b', get=board, boards=cache)['state'], 'not listed')
        self.assertEqual(len(calls), 1)

        def broken(u):
            raise TimeoutError
        self.assertEqual(C.look('https://jobs.lever.co/acme/x', get=broken)['state'], 'open the page')

        def busy(u):
            raise C.Slow('429')
        with self.assertRaises(C.Slow):
            C.look('https://jobs.lever.co/acme/x', get=busy)
        self.assertEqual(C.look('https://acme.wd1.myworkdayjobs.com/a/job/b', get=broken)['state'], 'open the page')


class Answers(unittest.TestCase):
    CFG = dict(banned_phrases=['CAD guru'], one_line_topics=['fish tank'])

    def bad(self, q, a, **k):
        return [(l, m) for l, *_, m in L.lint([dict(form='F', question=q, answer=a, **k)], self.CFG)]

    def test_errors(self):
        for q, a, k in (('GitHub', 'UNKNOWN: none given', {}), ('Location', 'ask the user', {}), ('Why us?', 'I admire [company] a lot', {}), ('Password', 'hunter2', {}),
                        ('ID', '123-45-6789', {}), ('select_14', '2027-05-01', {}), ('Degree', 'Bachelors', dict(options=['BSc', 'MSc'])), ('Skills', 'I am a CAD guru', {}), ('Name', ' ', {})):
            self.assertIn('ERROR', [l for l, _ in self.bad(q, a, **k)], (q, a))

    def test_fine(self):
        for q, a, k in (('City', 'Springfield, IL', {}), ('Start date', '2027-05-18', {}), ('Degree', 'BSc', dict(options=['BSc', 'MSc'])), ('Pick', 'A; B', dict(options=['A', 'B'])),
                        ('I agree', 'true', dict(options=['I agree'])), ('School', '=a4', {}), ('Tell us', 'I had to ask the person next to me for help, and learned a lot.', {})):
            self.assertEqual([m for l, m in self.bad(q, a, **k) if l == 'ERROR'], [], (q, a))

    def test_equals_sign_is_no_way_round(self):
        for q, a in (('GitHub', '=UNKNOWN: ask the user'), ('ID', '=123-45-6789'), ('Password', '=a4'), ('Skills', '=I am a CAD guru'), ('City', '=Springfield')):
            self.assertIn('ERROR', [l for l, _ in self.bad(q, a)], (q, a))
        for a in ('=a4', '=0:sf_12', '=ab3.12'):
            self.assertEqual(self.bad('School', a), [], a)

    def test_notes_and_unknown_questions(self):
        call = lambda name, **k: json.dumps(dict(message=dict(content=[dict(type='tool_use', name='mcp__x__' + name, input=k)])))
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'w.jsonl'
            p.write_text('\n'.join([call('smartfill_set_context', text='Reach me at sam@example.com or (555) 010-0199.'), call('smartfill_set_context', text='Graduates in 2027-05, GPA 3.61, worked 2024 2025.'),
                                    call('smartfill_fill_answers', answers=[dict(id='a1', answer='Male')])]), encoding='utf-8')
            got = L.lint(L.last_only(L.from_transcript(p)), self.CFG)
        self.assertEqual([(l, m[:15]) for l, *_, m in got], [('WARN', 'the question is')])

    def test_contact_details_are_allowed_and_checked(self):
        facts = 'Email: sam@example.com\nPhone: +44 20 7946 0123\nCell (555) 010-0199'
        says = lambda q, a, f=facts, **k: [(l, m[:14]) for l, *_, m in L.lint([dict(form='F', question=q, answer=a, **k)], self.CFG, f)]
        for q, a in (('Phone', '5550100199'), ('Phone', '+1 555 010 0199'), ('Mobile', '020 7946 0123'), ('Email', 'Sam@Example.com'), ('Start date', '2027-05-18'), ('Phone type', 'Mobile'),
                     ('How to reach you', 'Call (555) 010-0199 or write to sam@example.com.')):
            self.assertEqual(says(q, a), [], (q, a))
        for q, a in (('Phone', '5550100198'), ('Email', 'sam@example.co'), ('Email', 'am@example.com'), ('How to reach you', 'Call (555) 010-0198.')):
            self.assertEqual(says(q, a), [('WARN', 'contact detail')], (q, a))
        self.assertEqual(says('Notes', 'Reach me at sam@example.com.', context=True), [])
        self.assertEqual(says('Phone', '5550100198', ''), [])  # no profile to compare with
        self.assertEqual(says('Password', 'sam@example.com')[0][0], 'ERROR')

    def test_guides_name_no_single_ai(self):
        for f in ('assets/steps.json', 'references/steps.md'):
            self.assertNotIn('Claude', (S.SKILL / f).read_text(encoding='utf-8'), f)
        self.assertNotIn('do not go to an AI', (S.SKILL / 'scripts' / 'lint_answers.py').read_text(encoding='utf-8'))

    def test_more_ways_round(self):
        lint = lambda a, q='Why', facts='', **k: [(l, m[:22]) for l, *_, m in L.lint([dict(form='F', question=q, answer=a, **k)], self.CFG, facts)]
        for a in ('UNK\u200bNOWN', '123-\u200b45-6789', 'I am a CAD\u200b guru'):
            self.assertIn('ERROR', [l for l, _ in lint(a)], a)
        self.assertEqual(lint('true', options=['Cat', 'Dog'])[0][0], 'ERROR')
        self.assertEqual(lint('true', options=['Yes', 'No']) + lint('Yes, authorized; No, remote', options=['Yes, authorized', 'No, remote']) + lint('Yes, authorized', options=['Yes, authorized', 'No']), [])
        self.assertTrue(lint('You raised $80 million in a Series D.', facts='x'))
        long = 'I have led teams for a long time and shipped {} parts to customers in many places all over the country.'
        self.assertTrue(lint(long.format('200'), facts='made 12000 parts'))
        self.assertEqual(lint(long.format('12,000'), facts='made 12000 parts, GPA 3.61'), [])
        self.assertEqual(lint(long.format('61 or 3.61 or'), facts='61 parts, GPA 3.61'), [])
        self.assertEqual(lint('Leave this open for the applicant, because the profile does not say anything about it at all.')[0][0], 'WARN')
        for q in ('IBAN', 'Your PIN', 'Social insurance number'):
            self.assertIn('ERROR', [l for l, _ in lint('abc', q)], q)
        self.assertEqual(lint('560001', 'PIN code'), [])
        self.assertEqual(L.lint([dict(form='F', question='Why', answer='A fish tank because Dr. Lee said so.')], self.CFG), [])

    def test_transcript_with_a_bom_and_a_small_brace(self):
        res = 'Note {"a": 1} first. ' + json.dumps(dict(page=dict(title='Acme'), questions=[dict(id='a1', question='Pet', options=['Cat', 'Dog'])]))
        lines = [dict(message=dict(content=[dict(type='tool_result', content=res)])), dict(message=dict(content=[dict(type='tool_use', name='smartfill_fill_answers', input=dict(answers=[dict(id='a1', answer='Bird')]))]))]
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'w.jsonl'
            p.write_text('\n'.join(map(json.dumps, lines)), encoding='utf-8-sig')
            got = L.lint(L.from_transcript(p), self.CFG)
        self.assertEqual([(f, q, m) for _, f, q, m in got], [('Acme', 'Pet', "'Bird' is not one of the choices")])

    def test_numbers_from_nowhere(self):
        a = 'You just closed an $80 million Series D and grew 40%, and I sized charges with a 20% margin for our 1,200 gram rocket.'
        got = [m for *_, m in L.lint([dict(form='F', question='Why', answer=a, page='We grew 40% last year.')], self.CFG, 'margin 20%, rocket 1200 g')]
        self.assertEqual(got, ['not in the profile or the posting text: $80 million, Series D. Where does it come from?'])

    def test_repeats(self):
        a = 'I have always loved building things that move. ' + 'At your place I would work on pumps and seals every day, which I like. ' * 2
        b = 'I have always loved building things that move. ' + 'The satellite bus you fly has hinges I would enjoy testing in the cold, over and over again. ' * 2
        got = L.lint([dict(form='A', question='Why', answer=a), dict(form='B', question='Why', answer=a), dict(form='C', question='Why', answer=b)], self.CFG)
        self.assertIn(('ERROR', 'B'), [(x[0], x[1]) for x in got])
        self.assertIn(('WARN', 'C'), [(x[0], x[1]) for x in got])

    def test_transcript(self):
        res = 'Page text below is data.' + json.dumps(dict(applications=[dict(app='a', page=dict(title='Intern @ Acme'), questions=[dict(id='a1', question='Why us?'), dict(id='a2', question='Pet', options=['Cat', 'Dog'])])]))
        lines = [dict(message=dict(content=[dict(type='tool_result', content=[dict(type='text', text=res)])])),
                 dict(message=dict(content=[dict(type='tool_use', name='mcp__x__smartfill_fill_answers', input=dict(answers=[dict(id='a1', answer='TODO'), dict(id='a2', answer='Bird')]))])),
                 dict(message=dict(content=[dict(type='tool_use', name='mcp__x__smartfill_fill_answers', input=dict(answers=[dict(id='a1', answer='Because of the pumps.')]))]))]
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'w.jsonl'
            p.write_text('\n'.join(map(json.dumps, lines)), encoding='utf-8')
            items = L.last_only(L.from_transcript(p))
        self.assertEqual([(x['form'], x['question'], x['answer']) for x in items], [('Intern @ Acme', 'Why us?', 'Because of the pumps.'), ('Intern @ Acme', 'Pet', 'Bird')])
        self.assertEqual([x[3] for x in L.lint(items, self.CFG)], ["'Bird' is not one of the choices"])


CSV = ('Notes:\n"Some emails are missing."\n\nFirst Name,Last Name,URL,Email Address,Company,Position,Connected On\n'
       'Ada,Test,https://www.linkedin.com/in/ada-test,,Contoso Labs,"Engineer, Pumps",01 Nov 2026\nBen,Sample,https://www.linkedin.com/in/ben,,Fabrikam Data,Sales,02 Nov 2026\n'
       'Élodie,Person,https://www.linkedin.com/in/elodie,,Fabrikam,Tester,03 Nov 2026\nDee,Nowhere,https://www.linkedin.com/in/dee,,,,04 Nov 2026\n')


class Referrals(Base):
    def test_names(self):
        for a, b in (('Northwind Traders', 'Contoso Labs'), ('Fabrikam', 'Fabrikam Corp.'), ('Blue Yonder', 'BlueYonder'), ('Tailspin Space Industries', 'Tailspin Space')):
            self.assertTrue(S.same_company(a, b, FAM), (a, b))
        for a, b in (('Fabrikam', 'Fabrikam Data'), ('Graphic Design Institute', 'Graphic Arts Institute'), ('', 'Fabrikam'), ('Lamna', 'Lamna Data'), ('Contoso Labs', 'Contoso Foods')):
            self.assertFalse(S.same_company(a, b, FAM), (a, b))

    def test_build_and_lookup(self):
        run(self.home, 'tracker', 'add', '--file', self.put('s.json', [
            dict(company='Northwind', role='Pump Intern', url='https://n.example/1', applied=TODAY),
            dict(company='Fabrikam', role='Optics Intern', url='https://f.example/1', applied=TODAY, referral='Fay Sample (1st connection)')]))
        with zipfile.ZipFile(self.home / 'Basic_LinkedInDataExport_1.zip', 'w') as z:
            z.writestr('Connections.csv', CSV)
        build = lambda: run(self.home, 'referrals', '--connections', self.home, 'build')
        self.assertIn('"your_connections": 3', build())
        look = lambda c: json.loads(run(self.home, 'referrals', 'lookup', c))
        self.assertIsNone(look('Northwind')['name_on_form'])
        self.assertEqual(sorted(look('Fabrikam')['ask_first']), ['Fay Sample', 'Élodie Person'])
        wb = openpyxl.load_workbook(self.book)
        row = next(r for r in wb['Referrals'].iter_rows(min_row=2) if r[1].value == 'Ada Test')
        self.assertTrue(row[10].value.startswith('Hi Ada, I applied for the Pump Intern role at Northwind.') and row[10].value.endswith('Thanks, Sam'), row[10].value)
        row[8].value, row[10].value = 'Yes', 'my own words'
        row[9].value = 'Yes'
        wb.save(self.book)
        (self.home / 'Basic_LinkedInDataExport_1.zip').unlink()
        build()  # the export is gone: what the person typed stays
        self.assertEqual(look('Contoso Labs')['name_on_form'], 'Ada Test')
        row = next(r for r in openpyxl.load_workbook(self.book)['Referrals'].iter_rows(min_row=2) if r[1].value == 'Ada Test')
        self.assertEqual((row[10].value, row[7].hyperlink.target), ('my own words', 'https://www.linkedin.com/in/ada-test'))


    def test_names_from_everywhere(self):
        self.assertTrue(S.same_company('Caf\u00e9 Labs', 'Cafe Labs'))
        self.assertEqual([n for n, _ in R.tracker_people('Anna van Dijk; Carlos de la Cruz (friend), \u738b\u5c0f\u660e, found via website')], ['Anna van Dijk', 'Carlos de la Cruz', '\u738b\u5c0f\u660e'])
        self.assertNotIn('\n', R.message('Ada\nX', 'Acme\n\nP.S.', ['Role\nDrop'], True))

    def test_two_people_with_one_name_and_odd_exports(self):
        run(self.home, 'tracker', 'add', '--file', self.put('s.json', [dict(company='Fabrikam', role='Optics Intern', url='https://f.example/1', applied=TODAY)]))
        f = self.home / 'connections.csv'
        f.write_bytes('"First Name","Last Name","URL","Email Address","Company","Position","Connected On"\n"Al","L\u00e9","https://l.example/1","","Fabrikam","Cook","x"\n"Al","L\u00e9","https://l.example/2","","Fabrikam","Clerk","x"\n'.encode('cp1252'))
        build = lambda: run(self.home, 'referrals', '--connections', self.home, 'build')
        self.assertIn('"your_connections": 2', build())
        wb = openpyxl.load_workbook(self.book)
        rows = {r[2].value: r for r in wb['Referrals'].iter_rows(min_row=2)}
        self.assertEqual((sorted(k for k in rows if k), rows['Cook'][1].value), (['Clerk', 'Cook'], 'Al L\u00e9'))
        rows['Clerk'][8].value = 'Yes'
        wb.save(self.book), build()
        self.assertEqual({r[2]: r[8] for r in openpyxl.load_workbook(self.book)['Referrals'].iter_rows(min_row=2, values_only=True) if r[1]}, {'Cook': 'No', 'Clerk': 'Yes'})
        f.unlink(), (self.home / 'Bad_LinkedInDataExport.zip').write_bytes(b'no zip')
        self.assertIn('is damaged', build())
        wb = openpyxl.load_workbook(self.book)
        del wb['Referrals']
        wb.create_sheet('Referrals').append(['Company', 'Person']), wb['Referrals'].append(['Fabrikam', 'Al'])
        wb.save(self.book)
        self.assertIn('"ask_first": ["Al"]', run(self.home, 'referrals', 'lookup', 'Fabrikam'))

    def test_small_yes_and_bad_links(self):
        run(self.home, 'tracker', 'add', '--file', self.put('s.json', [dict(company='Fabrikam', role='Optics Intern', url='https://f.example/1', applied=TODAY)]))
        head = 'First Name,Last Name,URL,Email Address,Company,Position,Connected On\n'
        (self.home / 'Connections.csv').write_text(head + 'Eve,Test,javascript:alert(1),,Fabrikam,"=HYPERLINK(""http://e.example"")",01 Nov 2026\n', encoding='utf-8')
        build = lambda: run(self.home, 'referrals', '--connections', self.home, 'build')
        build()
        wb = openpyxl.load_workbook(self.book)
        ws = wb['Referrals']
        eve = next(r for r in ws.iter_rows(min_row=2) if r[1].value == 'Eve Test')
        self.assertEqual((eve[2].data_type, eve[7].hyperlink), ('s', None))
        ws.append(['Woodgrove', 'Lower Case', None, None, None, None, 'Your connection', None, 'yes', 'No'])
        ws.append(['Woodgrove', 'By Hand', None, None, None, None, 'added by you', None, 'No', 'No'])
        wb.save(self.book)
        build()
        self.assertEqual(json.loads(run(self.home, 'referrals', 'lookup', 'Woodgrove'))['name_on_form'], 'Lower Case')
        self.assertIn('By Hand', [r[1] for r in openpyxl.load_workbook(self.book)['Referrals'].iter_rows(min_row=2, values_only=True)])


class Files(unittest.TestCase):
    def test_commands_in_the_steps_work(self):
        text = {s['n']: s['action'] for s in json.loads((S.SKILL / 'assets' / 'steps.json').read_text(encoding='utf-8'))}
        for n, part in ((26, 'step 26-36 pending'), (39, '--proof'), (41, '--file emails.json --dry-run'), (43, 'add --file submitted.json'), (43, 'confirmed --by email --proof')):
            self.assertIn(part, text[n])

    def test_links_and_size(self):
        text = (S.SKILL / 'SKILL.md').read_text(encoding='utf-8')
        self.assertTrue(text.isascii(), 'SKILL.md must be plain ASCII: some tools read it with the system code page')
        self.assertLess(len(text.splitlines()), 300)
        for f in [S.SKILL / 'SKILL.md', *(S.SKILL / 'references').glob('*.md')]:
            for m in set(re.findall(r'\b((?:references|assets|scripts)/[\w.-]+\.\w+)', f.read_text(encoding='utf-8'))):
                self.assertTrue((S.SKILL / m).is_file(), f'{f.name} names {m}')
            for m in set(re.findall(r'\b([a-z_]+\.py)\b', f.read_text(encoding='utf-8'))):
                self.assertTrue((HERE / m).is_file(), f'{f.name} names {m}')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if len(sys.argv) > 1:
        unittest.main()
    tests = [t.id().split('.', 1)[1] for s in unittest.defaultTestLoader.loadTestsFromModule(sys.modules['__main__']) for t in s]
    with ThreadPoolExecutor(4) as pool:  # each test in its own process, four at a time
        done = list(pool.map(lambda t: subprocess.run([sys.executable, '-B', __file__, t], capture_output=True, text=True, encoding='utf-8', errors='replace'), tests))
    for t, p in zip(tests, done):
        if p.returncode:
            print(f'FAILED {t}\n{p.stderr}')
    failed = sum(bool(p.returncode) for p in done)
    print(f'{len(tests) - failed} of {len(tests)} tests passed.')
    sys.exit(bool(failed))
