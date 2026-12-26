"""Makes the person's own folder: config, profile, resume rules, lessons file and tracker. Never overwrites a file.
It also notes the folder in one line in ~/.smartfill-home, so a later chat finds it. Another folder is noted there already? Then that stays, unless --default.

  setup_home.py --home "C:/Users/me/Job Search" --name "Sam Example"
"""
import argparse, json, shutil, sys
from pathlib import Path
from sf_common import CONFIG_NAME, POINTER, SKILL, load_config, newest_tracker, utf8, write_json
import tracker


def main():
    utf8()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--home', required=True), ap.add_argument('--name', default=''), ap.add_argument('--default', action='store_true')
    a = ap.parse_args()
    home = Path(a.home).expanduser().resolve()
    home.mkdir(parents=True, exist_ok=True)
    (home / 'resumes').mkdir(exist_ok=True)
    made = []
    conf = home / CONFIG_NAME
    if not conf.exists():
        base = json.loads((SKILL / 'assets' / 'config-template.json').read_text(encoding='utf-8'))
        write_json(conf, dict(base, home=home.as_posix(), sign_name=a.name.split()[0] if a.name.strip() else ''))
        made.append(conf.name)
    for src, to in (('profile-template.md', 'profile.md'), ('resume-rules-template.json', 'resume-rules.json'), ('lessons-template.md', 'lessons.md')):
        if not (home / to).exists():
            shutil.copy2(SKILL / 'assets' / src, home / to)
            made.append(to)
    cfg = load_config(None, home)
    if not newest_tracker(cfg, home, must=False):
        tracker.init(cfg, home)
        made.append('tracker')
    if a.default or not POINTER.exists():
        POINTER.parent.mkdir(parents=True, exist_ok=True)
        POINTER.write_text(str(home), encoding='utf-8')
    elif POINTER.read_text(encoding='utf-8').strip() != str(home):
        print(f'{POINTER} still names another folder, so pass --home for this one, or run again with --default.')
    print(f'{home}\nMade: {", ".join(made) or "nothing, it was all there"}')
    print('Next: fill in profile.md with the person. A resume PDF goes in "resumes" once there is one.')


if __name__ == '__main__':
    main()
