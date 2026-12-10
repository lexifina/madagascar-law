"""Appends the constitutional texts of the Refondation transition (from 14 October 2025) to the madagascar-law
repository (append-only: new commits on top of main, nothing rewritten).

    python -X utf8 append.py --repo DIR [--base REF] [--offline] [--src DIR] [--committer-date EPOCH] [--dry-run --out DIR]

Since the High Constitutional Court (Haute Cour Constitutionnelle, HCC) found the Presidency vacant on 14 October 2025,
Madagascar has been governed under the Constitution of 11 December 2010 (constitution/art-*.md, left unchanged: no
ordonnance, charter or constitutional law suspended or amended it), as applied by decisions and opinions of the HCC.
This script adds the five texts the transition rests on under constitution/refondation-2025/:

1. Without --offline it downloads each text from the HCC's own site (WordPress REST API,
   https://www.hcc.gov.mg/?rest_route=/wp/v2/posts/<id>) into --src, checks the sha256 of the page body
   (content.rendered, UTF-8) against SOURCES and checks that its text equals the copy kept beside this script
   (hcc/<folder>.txt; --write-copies writes those copies instead). With --offline it reads only the copies.
2. The text is the page body's HTML paragraphs, one per line: tags removed, entities decoded, runs of white space
   folded to one space. Nothing else is changed (spelling, numbering of the considérants, paragraph breaks as
   published).
3. Each text becomes a folder: visas.md (from "La Haute Cour Constitutionnelle," through "Après en avoir délibéré"),
   considerants.md (up to the operative part), art-001.md ... (one file per article of the operative part, the article
   label as heading, as in constitution/), deliberation.md ("Ainsi délibéré ..." and the members sitting) and
   README.md (text, date, source, sha256). constitution/refondation-2025/README.md says what applies.
4. Commits, made with a temporary index (the working tree is not touched): one per text, oldest first, authored by
   the text (an address at hcc.gov.mg.invalid) and dated noon Indian/Antananarivo (UTC+3) on its date, with the
   trailers In-force, Source and Kind: constitution; then one commit by Lexifina with the folder README and
   tools/constitution/. All are committed by Lexifina <madagascar-law@lexifina.com>; committer dates are
   --committer-date (default now), never earlier than the base's, one second apart. Nothing is pushed: the new head is
   printed, to push with `git push origin <sha>:refs/heads/main`. If the base already holds these files, nothing is
   made.
"""
import argparse
import datetime as dt
import hashlib
import html
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
COPIES = HERE / 'hcc'
FOLDER = 'constitution/refondation-2025'
TOOLS = 'tools/constitution'
COMMITTER = ('Lexifina', 'madagascar-law@lexifina.com')
RETRIEVED = '2026-12-10'
API = 'https://www.hcc.gov.mg/?rest_route=/wp/v2/posts/{post}'
PAGE = 'https://www.hcc.gov.mg/?p={post}'
TZ = dt.timezone(dt.timedelta(hours=3))  # Indian/Antananarivo, no daylight saving

DECISION = "date de la décision ; article 120 de la Constitution : sans recours, elle s'impose à tous les pouvoirs publics"
AVIS = "date de l'avis, rendu sur saisine au titre de l'article 119 de la Constitution"

SOURCES = [
    dict(key='decision-10-hcc-d3-2025-10-14', post=9647, kind='Décision', number='10-HCC/D3', date='2025-10-14',
         date_fr='14 octobre 2025', evidence=DECISION,
         sha256='33890f0abc784872e004ecd529fcb3e5842c45aeed62ae500b11bc056d0c021d',
         summary="La Haute Cour Constitutionnelle constate la vacance des postes de Président de la République et de "
                 "Président du Sénat (article 52 de la Constitution) et l'impossibilité pour le Gouvernement de "
                 "suppléer, invite l'autorité militaire incarnée par le Colonel RANDRIANIRINA Michaël à exercer les "
                 "fonctions de Chef de l'État et dispose que les institutions et organes constitutionnels en place "
                 "continuent d'exercer leurs pouvoirs habituels. La Constitution du 11 décembre 2010 n'est ni "
                 "suspendue ni modifiée ; son article 53, alinéa 2, interdit l'application des articles 60, 100, "
                 "103, 162 et 163 jusqu'à l'investiture d'un nouveau Président."),
    dict(key='decision-13-hcc-d3-2025-11-06', post=9688, kind='Décision', number='13-HCC/D3', date='2025-11-06',
         date_fr='6 novembre 2025', evidence=DECISION,
         sha256='4cb0907a8c3e50e196e53200ebb2b73193a1f55a142be2a3c2ab2eb51b2bc1fd',
         summary="Interprétation de l'article 4 de la décision n° 10-HCC/D3 : les mandats des membres de "
                 "l'Assemblée nationale, du Sénat et de la HCC restent ceux des articles 69, 80 et 114 de la "
                 "Constitution ; le report du scrutin présidentiel (article 53, alinéa 1 : 30 à 60 jours) est "
                 "envisageable sous le contrôle de la HCC."),
    dict(key='decision-16-hcc-d3-2025-11-18', post=9726, kind='Décision', number='16-HCC/D3', date='2025-11-18',
         date_fr='18 novembre 2025', evidence=DECISION,
         sha256='50f85b89519f5b788373a6e81021f60fe62f4ebb4e8920e399b96b1409823f1e',
         summary="Interprétation de l'article 3 de la décision n° 10-HCC/D3 : quatre officiers ont le titre de "
                 "Haut Conseiller de la Refondation ; l'organisation et le fonctionnement de la Présidence de la "
                 "Refondation de la République relèvent d'un décret du Président de la Refondation."),
    dict(key='avis-02-hcc-av-2026-01-19', post=9804, kind='Avis', number='02-HCC/AV', date='2026-01-19',
         date_fr='19 janvier 2026', evidence=AVIS,
         sha256='3da69e1a60c38334b60ccc9126c766921a75630b61320557f83622796697c64e',
         summary="Le mandat du Sénat ayant expiré le 18 janvier 2026, le pouvoir législatif défini par l'article "
                 "68 de la Constitution est exercé par la seule Assemblée nationale jusqu'à la mise en place "
                 "effective du nouveau Sénat."),
    dict(key='avis-06-hcc-av-2026-11-04', post=10133, kind='Avis', number='06-HCC/AV', date='2026-11-04',
         date_fr='4 novembre 2026', evidence=AVIS,
         sha256='30eabd442fe886a3652e4039309ab9b7bc2fbee74343225962cb9bf807224506',
         summary="Un référendum adoptant une nouvelle Constitution peut précéder l'élection présidentielle. "
                 "L'article 162 étant inapplicable (article 53, alinéa 2), la procédure en est transposée : "
                 "initiative du Président de la Refondation de la République en Conseil des ministres, approbation "
                 "par les trois quarts des membres de l'Assemblée nationale, puis référendum obligatoire ; "
                 "plusieurs options peuvent être soumises au choix des électeurs, ce qui suppose de modifier la loi "
                 "organique sur les élections et les référendums."),
]

ART = re.compile(r'^Article\s*(premier|\d+)\b\s*(?:[.:]\s*)?(?:[-–—]\s*)?(?::\s*)?')


def git(repo, *args, env=None, data=None):
    r = subprocess.run(['git', *args], cwd=repo, input=data, capture_output=True, env=env)
    if r.returncode:
        sys.exit(f'git {" ".join(args[:3])}: {r.stderr.decode("utf-8", "replace").strip()}')
    return r.stdout.decode('utf-8')


def text_of(body: str) -> str:
    """The page body as text: one paragraph per line, tags removed, entities decoded, white space folded."""
    s = re.sub(r'(?i)</p\s*>|<br\s*/?>|</h[1-6]\s*>|</li\s*>|</div\s*>', '\n', body)
    s = html.unescape(re.sub(r'<[^>]+>', '', s))
    lines = (re.sub(r'\s+', ' ', line).strip() for line in s.split('\n'))
    return '\n'.join(line for line in lines if line) + '\n'


def title_of(raw: str) -> str:
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', raw))).strip()


def fetch(src: Path, write_copies: bool) -> dict:
    """Downloads every text, checks it, and returns {key: title as published}."""
    src.mkdir(parents=True, exist_ok=True)
    COPIES.mkdir(exist_ok=True)
    titles = {}
    for s in SOURCES:
        req = urllib.request.Request(API.format(post=s['post']), headers={'User-Agent': 'Mozilla/5.0 (law-archive)'})
        raw = urllib.request.urlopen(req, timeout=120).read()
        (src / f'hcc-{s["post"]}.json').write_bytes(raw)
        post = json.loads(raw.decode('utf-8'))
        body = post['content']['rendered']
        digest = hashlib.sha256(body.encode('utf-8')).hexdigest()
        if digest != s['sha256']:
            sys.exit(f'{s["key"]}: page body sha256 {digest}, expected {s["sha256"]}: the published text changed')
        text, copy = text_of(body), COPIES / f'{s["key"]}.txt'
        if write_copies:
            copy.write_bytes(text.encode('utf-8'))
        elif copy.read_text(encoding='utf-8') != text:
            sys.exit(f'{s["key"]}: the text differs from {copy.name}')
        titles[s['key']] = title_of(post['title']['rendered'])
    return titles


def parse(text: str) -> dict:
    lines = text.splitlines()
    v_end = next(i for i, l in enumerate(lines) if l.startswith('Après en avoir délibéré'))
    a_start = next(i for i, l in enumerate(lines) if i > v_end and re.match(r'^Article\s*premier\b', l))
    d_start = next(i for i, l in enumerate(lines) if i > a_start and l.startswith('Ainsi délibéré'))
    if not lines[0].startswith('La Haute Cour Constitutionnelle'):
        sys.exit(f'unexpected opening: {lines[0][:60]}')
    articles = []
    for line in lines[a_start:d_start]:
        m = ART.match(line)
        if m:
            n = 1 if m.group(1) == 'premier' else int(m.group(1))
            if n != len(articles) + 1:
                sys.exit(f'article {n} out of order')
            articles.append([line[m.end():]])
        else:
            articles[-1].append(line)
    return dict(visas=lines[:v_end + 1], considerants=lines[v_end + 1:a_start], articles=articles,
                deliberation=lines[d_start:])


def render(doc: dict) -> dict:
    files = {'visas.md': '# Visas\n' + '\n'.join(doc['visas']) + '\n',
             'considerants.md': '# Considérants\n' + '\n'.join(doc['considerants']) + '\n'}
    for n, body in enumerate(doc['articles'], 1):
        head = 'Article premier' if n == 1 else f'Article {n}'
        files[f'art-{n:03d}.md'] = f'# {head}\n' + '\n'.join(body) + '\n'
    files['deliberation.md'] = '# Délibération\n' + '\n'.join(doc['deliberation']) + '\n'
    return files


def readme(s: dict, title: str, doc: dict) -> str:
    n = len(doc['articles'])
    effect = ("s'impose à tous les pouvoirs publics (article 120 de la Constitution)" if s['kind'] == 'Décision'
              else "avis rendu au titre de l'article 119 de la Constitution")
    return f"""# {s['kind']} n° {s['number']} du {s['date_fr']}

{title}

- Juridiction : Haute Cour Constitutionnelle (HCC) ; {effect}
- Date : {s['date']} (en vigueur : {s['date']})
- Source : texte officiel publié par la HCC, <{PAGE.format(post=s['post'])}>, récupéré le {RETRIEVED} par <{API.format(post=s['post'])}>
- sha256 du corps de la page (content.rendered, UTF-8) : `{s['sha256']}`
- Journal officiel : publication prévue par le texte ; numéro du J.O. non trouvé
- Fichiers : visas.md, considerants.md, art-001.md à art-{n:03d}.md (dispositif, {n} articles), deliberation.md
- Texte : paragraphes tels que publiés (balises retirées, espaces normalisés) ; orthographe et numérotation des considérants inchangées

{s['summary']}
"""


FOLDER_README = """# Refondation de la République (depuis le 14 octobre 2025)

La Constitution du 11 décembre 2010 (Quatrième République, fichiers `constitution/art-*.md`) reste formellement en
vigueur. Elle n'a été ni suspendue ni révisée : aucune ordonnance, charte ou loi constitutionnelle de transition n'a été
prise. La transition repose sur les décisions et avis de la Haute Cour Constitutionnelle (HCC) ci-dessous, rendus en
application de cette Constitution. Les décrets et arrêtés pris depuis octobre 2025 (CNLEGIS) visent « la
Constitution » et la décision n° 10-HCC/D3 du 14 octobre 2025, et aucun autre texte constitutionnel.

| Date | Texte | Objet | Dossier |
| --- | --- | --- | --- |
{rows}

## Ce qui s'applique autrement

- Présidence (article 52) : vacance de la Présidence de la République et de la présidence du Sénat, impossibilité pour
  le Gouvernement de suppléer ; le Colonel RANDRIANIRINA Michaël exerce les fonctions de Chef de l'État, sous le titre
  de Président de la Refondation de la République (décision n° 10-HCC/D3, articles 1 à 3).
- Article 53, alinéa 2 : jusqu'à l'investiture d'un nouveau Président, il ne peut être fait application des articles
  60 (dissolution de l'Assemblée nationale), 100 (question de confiance), 103 (motion de censure), 162 et 163
  (révision de la Constitution). La décision n° 10-HCC/D3 en déduit l'interdiction de dissoudre les institutions et
  organes prévus par la Constitution.
- Article 53, alinéa 1 (élection dans un délai de 30 à 60 jours) : la décision n° 10-HCC/D3 invite à organiser
  l'élection dans les 60 jours ; la décision n° 13-HCC/D3 juge le report du scrutin présidentiel envisageable sous le
  contrôle de la HCC.
- Institutions : les institutions et organes constitutionnels en place continuent d'exercer leurs pouvoirs (décision
  n° 10-HCC/D3, article 4) ; mandats de l'Assemblée nationale, du Sénat et de la HCC selon les articles 69, 80 et 114
  (décision n° 13-HCC/D3).
- Sénat : le mandat des sénateurs a expiré le 18 janvier 2026 à minuit (avis n° 01-HCC/AV du 19 janvier 2026) ; le
  pouvoir législatif (article 68) est exercé par la seule Assemblée nationale jusqu'à la mise en place du nouveau Sénat
  (avis n° 02-HCC/AV du 19 janvier 2026) ; les élections sénatoriales sont reportées sine die (avis n° 03-HCC/AV du 28
  janvier 2026).
- Nouvelle Constitution : selon l'avis n° 06-HCC/AV du 4 novembre 2026, elle peut être adoptée par référendum avant
  l'élection présidentielle, selon la procédure de l'article 162 transposée. Au {retrieved}, aucun projet n'a été
  adopté et aucun référendum n'a eu lieu.

Textes : ceux publiés par la HCC sur <https://www.hcc.gov.mg/>, récupérés le {retrieved} ; empreintes sha256 dans le
README.md de chaque dossier. Les textes sont reproduits sans modification ; `tools/constitution/append.py` les
recrée.
"""


def build():
    out = {}
    rows = []
    for s in SOURCES:
        text = (COPIES / f'{s["key"]}.txt').read_text(encoding='utf-8')
        doc = parse(text)
        title = TITLES[s['key']]
        files = render(doc)
        files['README.md'] = readme(s, title, doc)
        out[s['key']] = (s, doc, {f'{FOLDER}/{s["key"]}/{n}': b for n, b in files.items()})
        rows.append(f"| {s['date']} | {s['kind']} n° {s['number']} | {SHORT[s['key']]} | [{s['key']}/]({s['key']}/) |")
    return out, FOLDER_README.format(rows='\n'.join(rows), retrieved=RETRIEVED)


TITLES = {
    'decision-10-hcc-d3-2025-10-14': 'Décision n°10-HCC/D3 du 14 octobre 2025 concernant une requête aux fins de '
                                     'résolution sur une sortie de crise politique.',
    'decision-13-hcc-d3-2025-11-06': 'Décision n°13-HCC/D3 du 06 novembre 2025 concernant des requêtes en '
                                     'interprétation de l’article 4 de la décision n°10-HCC/D3 du 14 octobre 2025',
    'decision-16-hcc-d3-2025-11-18': 'Décision n°16-HCC/D3 du 18 novembre 2025 concernant une saisine du Président de '
                                     'la Refondation de la République de Madagascar aux fins d’interprétation de '
                                     'l’article 3 de la décision n°10-HCC/D3 du 14 octobre 2025',
    'avis-02-hcc-av-2026-01-19': 'Avis n°02-HCC/AV du 19 janvier 2026 sur la fin du mandat du Sénat',
    'avis-06-hcc-av-2026-11-04': 'Avis n°06-HCC/AV du 04 novembre 2026 relatif aux conditions d’une consultation '
                                 'référendaire portant sur l’évolution de l’ordre constitutionnel.',
}
SHORT = {
    'decision-10-hcc-d3-2025-10-14': "vacance de la Présidence ; fonctions de Chef de l'État confiées à l'autorité "
                                     "militaire ; institutions maintenues",
    'decision-13-hcc-d3-2025-11-06': 'mandats des institutions maintenus ; report du scrutin présidentiel envisageable',
    'decision-16-hcc-d3-2025-11-18': 'Hauts Conseillers de la Refondation ; décret sur la Présidence de la Refondation',
    'avis-02-hcc-av-2026-01-19': "pouvoir législatif exercé par la seule Assemblée nationale jusqu'au nouveau Sénat",
    'avis-06-hcc-av-2026-11-04': 'référendum sur une nouvelle Constitution avant la présidentielle ; procédure',
}


def noon(day: str) -> str:
    y, m, d = map(int, day.split('-'))
    return f'@{int(dt.datetime(y, m, d, 12, tzinfo=TZ).timestamp())} +0300'


def message(s: dict, doc: dict) -> str:
    n = len(doc['articles'])
    return f"""{TITLES[s['key']].rstrip('.')}

{s['summary']}

Texte publié par la Haute Cour Constitutionnelle, récupéré le {RETRIEVED} : visas, considérants, dispositif en {n}
articles (art-001.md à art-{n:03d}.md), délibération, dans {FOLDER}/{s['key']}/. La Constitution du 11 décembre 2010
(constitution/art-*.md) n'est pas modifiée.

In-force: {s['date']}
In-force-evidence: {s['evidence']}
Source: {PAGE.format(post=s['post'])}
Source-sha256: {s['sha256']} (content.rendered de {API.format(post=s['post'])})
Text-layer: born-digital
Kind: constitution
Act-path: {FOLDER}/{s['key']}
"""


TOOLS_MESSAGE = f"""{FOLDER}: README.md ; tools/constitution: append.py et les textes de la HCC

README.md dit ce qui s'applique depuis le 14 octobre 2025 : la Constitution du 11 décembre 2010, ni suspendue ni
révisée, telle qu'appliquée par les décisions et avis de la Haute Cour Constitutionnelle du dossier. append.py recrée
les dossiers à partir de hcc/*.txt (texte des pages de la HCC) et fait les commits ; sa docstring dit comment le lancer.

Kind: documentation
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--repo', help='a clone of lexifina/madagascar-law (a blob-less clone is enough)')
    ap.add_argument('--base', default='origin/main')
    ap.add_argument('--offline', action='store_true', help='do not download or check the HCC pages')
    ap.add_argument('--write-copies', action='store_true', help='write hcc/*.txt from the downloaded pages')
    ap.add_argument('--src', default='src', help='where the downloaded pages are kept (outside the repository)')
    ap.add_argument('--committer-date', type=int, default=None, help='epoch seconds; default now')
    ap.add_argument('--dry-run', action='store_true', help='write the files to --out and stop')
    ap.add_argument('--out', default=None, help='with --dry-run: folder to write the files to')
    a = ap.parse_args()
    if not a.offline:
        titles = fetch(Path(a.src), a.write_copies)
        for k, t in titles.items():
            if t != TITLES[k]:
                sys.exit(f'{k}: title as published differs: {t}')
    docs, folder_readme = build()
    for k, (s, doc, files) in docs.items():
        print(f'{k}: {len(doc["articles"])} articles, {len(doc["visas"])} visas lines, '
              f'{len(doc["considerants"])} considérants lines, {len(files)} files')
    if a.dry_run:
        if a.out:
            out = Path(a.out)
            for _, _, files in docs.values():
                for p, b in files.items():
                    (out / p).parent.mkdir(parents=True, exist_ok=True)
                    (out / p).write_bytes(b.encode('utf-8'))
            (out / FOLDER / 'README.md').write_bytes(folder_readme.encode('utf-8'))
        return
    repo = a.repo
    base = git(repo, 'rev-parse', a.base).strip()
    base_ct = int(git(repo, 'log', '-1', '--format=%ct', base).strip())
    ct = max(a.committer_date or int(time.time()), base_ct)
    if git(repo, 'ls-tree', '-r', '--name-only', base, '--', FOLDER).strip():
        print(f'the base already holds {FOLDER}: nothing to do')
        return
    with tempfile.TemporaryDirectory() as td:
        env = {**os.environ, 'GIT_INDEX_FILE': str(Path(td) / 'index')}

        def blob(data: bytes) -> str:
            return git(repo, 'hash-object', '-w', '--no-filters', '--stdin', data=data).strip()

        def commit(parent, changes, author, adate, cdate, msg):
            git(repo, 'read-tree', parent, env=env)
            info = ''.join(f'100644 {blob(b)}\t{p}\n' for p, b in changes.items())
            git(repo, 'update-index', '--index-info', env=env, data=info.encode('utf-8'))
            tree = git(repo, 'write-tree', env=env).strip()
            cenv = {**env, 'GIT_AUTHOR_NAME': author[0], 'GIT_AUTHOR_EMAIL': author[1], 'GIT_AUTHOR_DATE': adate,
                    'GIT_COMMITTER_NAME': COMMITTER[0], 'GIT_COMMITTER_EMAIL': COMMITTER[1], 'GIT_COMMITTER_DATE': cdate}
            return git(repo, '-c', 'i18n.commitEncoding=UTF-8', 'commit-tree', tree, '-p', parent, '-F', '-',
                       env=cenv, data=msg.encode('utf-8')).strip()

        head, made = base, []
        for i, (k, (s, doc, files)) in enumerate(docs.items()):
            author = (f'{s["kind"]} n° {s["number"]} du {s["date_fr"]}', f'{k}@hcc.gov.mg.invalid')
            head = commit(head, {p: b.encode('utf-8') for p, b in files.items()}, author, noon(s['date']),
                          f'@{ct + i} +0300', message(s, doc))
            made.append(head)
        tool_files = {f'{FOLDER}/README.md': folder_readme.encode('utf-8')}
        tool_files[f'{TOOLS}/append.py'] = Path(__file__).read_bytes()
        for p in sorted(COPIES.glob('*.txt')):
            tool_files[f'{TOOLS}/hcc/{p.name}'] = p.read_bytes()
        n = len(docs)
        head = commit(head, tool_files, COMMITTER, f'@{ct + n} +0300', f'@{ct + n} +0300', TOOLS_MESSAGE)
        made.append(head)
    print('\n'.join(made))
    print(f'push with: git push origin {head}:refs/heads/main')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
