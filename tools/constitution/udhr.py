"""Add the Universal Declaration of Human Rights, as the United Nations publishes it, as a reference text.

Run from the repository root, with standard-library Python 3.10 or later:

    python -X utf8 tools/constitution/udhr.py --src DIR --lang fr --named "<provision>"            # fetch, check, write
    python -X utf8 tools/constitution/udhr.py --src DIR --lang fr --named "<provision>" --commit   # ... and commit

What it does:

1. Fetches the Declaration's page on un.org in the given language (PAGES) into DIR (unless already there).
2. Cuts the page at its `<h2>` headings (the preamble and Articles 1 to 30) and writes one Markdown file each to
   international/universal-declaration-of-human-rights/ (preamble.md, art-001.md ... art-030.md, the heading as
   `# ` line, then one line per paragraph or numbered clause), and a README.md naming the instrument, the
   adopting body and date, the source and its sha256, and the provision of the constitution that names it.
3. Checks that the files, read in order, hold exactly the page's text between the preamble heading and the end of
   Article 30 (letters and digits, whitespace and markup aside), and that there are 30 Articles.
4. --commit: one commit on HEAD, authored by the General Assembly (resolution 217 A (III) of 10 December 1948),
   dated 1970-01-01 (the earliest date git keeps; the true date is in the `In-force:` trailer), `Kind: reference`;
   committer Lexifina <SLUG-law@lexifina.com>, dated now, never earlier than HEAD's committer date.
"""
import argparse
import datetime as dt
import hashlib
import html
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path.cwd()
PAGES = {'fr': 'https://www.un.org/fr/about-us/universal-declaration-of-human-rights',
         'en': 'https://www.un.org/en/about-us/universal-declaration-of-human-rights',
         'es': 'https://www.un.org/es/about-us/universal-declaration-of-human-rights',
         'ar': 'https://www.un.org/ar/about-us/universal-declaration-of-human-rights',
         'ru': 'https://www.un.org/ru/about-us/universal-declaration-of-human-rights',
         'zh': 'https://www.un.org/zh/about-us/universal-declaration-of-human-rights'}
TITLES = {'fr': 'Déclaration universelle des droits de l\'homme', 'en': 'Universal Declaration of Human Rights',
          'es': 'Declaración Universal de Derechos Humanos'}
DIR = 'international/universal-declaration-of-human-rights'


def text_of(frag: str) -> list:
    frag = re.sub(r'<br\s*/?>', '\n', frag)
    frag = re.sub(r'</p>|</li>', '\n', frag)
    s = html.unescape(re.sub(r'<[^>]+>', '', frag)).replace('\xa0', ' ')
    return [re.sub(r'[ \t]+', ' ', l).strip() for l in s.split('\n') if l.strip()]


def keep(s: str) -> str:
    return re.sub(r'[\W_]', '', html.unescape(re.sub(r'<[^>]+>', ' ', s)).replace('\xa0', ' '))


def git(*a, env=None):
    return subprocess.run(['git', *a], cwd=ROOT, capture_output=True, text=True, check=True, env=env).stdout


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', required=True, type=Path)
    ap.add_argument('--lang', required=True)
    ap.add_argument('--named', required=True, help='the provision of the constitution that names the Declaration')
    ap.add_argument('--slug', required=True)
    ap.add_argument('--tz', default='+00:00')
    ap.add_argument('--commit', action='store_true')
    a = ap.parse_args()
    url = PAGES[a.lang]
    a.src.mkdir(parents=True, exist_ok=True)
    f = a.src / f'udhr-{a.lang}.html'
    if not f.exists():
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=120) as r:
            f.write_bytes(r.read())
    raw = f.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    t = raw.decode('utf-8')
    heads = list(re.finditer(r'<h2[^>]*>(.*?)</h2>', t, re.S))
    start = next(i for i, m in enumerate(heads) if i + 1 < len(heads) and re.search(r'\b1\b|premier|first|primero|١|1', heads[i + 1].group(1), re.I))  # the preamble heading: the one before Article 1
    arts = heads[start + 1:start + 31]
    units = [heads[start]] + arts
    if len(arts) != 30:
        sys.exit(f'{len(arts)} Articles found')
    nxt = re.search(r'<h[1-6]|</div>', t[arts[-1].end():])
    end = arts[-1].end() + nxt.start()
    files = {}
    for i, m in enumerate(units):
        body = t[m.end(): units[i + 1].start() if i + 1 < len(units) else end]
        name = 'preamble.md' if i == 0 else f'art-{i:03d}.md'
        head = html.unescape(re.sub(r'<[^>]+>', '', m.group(1))).replace('\xa0', ' ').strip()
        files[name] = '# ' + head + '\n' + '\n'.join(text_of(body)) + '\n'
    want = keep(t[units[0].start(): end])
    got = keep(''.join(files.values()).replace('# ', ''))
    ok = sum(1 for n, v in files.items() if keep(v.replace('# ', '')) in want)
    print(f'{ok}/{len(files)} files match the page; whole text equal: {got == want}')
    if got != want or ok != len(files):
        sys.exit(1)
    out = ROOT / DIR
    out.mkdir(parents=True, exist_ok=True)
    for n, v in files.items():
        (out / n).write_text(v, encoding='utf-8', newline='\n')
    title = TITLES.get(a.lang, TITLES['en'])
    readme = (f'# {title}\n\n'
              f'{title} (Universal Declaration of Human Rights), adopted and proclaimed by the General Assembly of the '
              'United Nations in resolution 217 A (III) of 10 December 1948.\n\n'
              f'A reference text: it is not a law of this state; the constitution names it ({a.named}).\n\n'
              f'- Files: `preamble.md` and `art-001.md` to `art-030.md`, one per Article, as the United Nations publishes '
              f'the text.\n- Source: {url} (sha256 `{sha}`), retrieved {dt.date.today().isoformat()}.\n'
              '- Reproduce: `tools/constitution/udhr.py` (see its docstring).\n')
    (out / 'README.md').write_text(readme, encoding='utf-8', newline='\n')
    tools = ROOT / 'tools' / 'constitution'
    tools.mkdir(parents=True, exist_ok=True)
    me = Path(__file__).resolve()
    if me != (tools / 'udhr.py').resolve():
        (tools / 'udhr.py').write_bytes(me.read_bytes())
    if a.commit:
        floor = int(git('log', '-1', '--format=%ct', 'HEAD').strip())
        now = max(int(dt.datetime.now(dt.timezone.utc).timestamp()), floor)
        email = f'{a.slug}-law@lexifina.com'
        env = dict(os.environ, GIT_AUTHOR_NAME='United Nations General Assembly resolution 217 A (III)',
                   GIT_AUTHOR_EMAIL='ga-res-217-a-iii@un.org.invalid', GIT_AUTHOR_DATE=f'1970-01-01T12:00:00{a.tz}',
                   GIT_COMMITTER_NAME='Lexifina', GIT_COMMITTER_EMAIL=email, GIT_COMMITTER_DATE=f'{now} +0000')
        git('add', DIR, 'tools/constitution/udhr.py')
        msg = (f'International: {title} (reference text)\n\n'
               f'The Universal Declaration of Human Rights of 10 December 1948, as the United Nations publishes it; '
               f'named by the constitution ({a.named}).\n\n'
               f'In-force: 1948-12-10\nSource: {url}\nKind: reference\n')
        git('-c', 'user.name=Lexifina', '-c', f'user.email={email}', 'commit', '-q', '-m', msg, env=env)
        print(git('log', '-1', '--format=%H').strip())


if __name__ == '__main__':
    main()
