"""Rebuild constitution/mg/ (the Malagasy text of the Constitution of 11 December 2010).

    python -X utf8 tools/constitution/append_mg.py [--pdf Constitution_mg.pdf] [--out constitution/mg]

Needs `pdftotext` (xpdf/poppler) on the PATH. Downloads the Malagasy PDF published on the National Assembly site
(the site refuses automated requests, so the copy of 30 September 2025 held by the Internet Archive is used), checks its
sha256, converts it with `pdftotext -layout` and runs tools/constitution/mg_build.py: paragraphs are the blank-line
separated blocks of the layout text, page numbers are dropped, line-end hyphens are kept where the hyphenated compound
occurs mid-line elsewhere in the text. One file per article (art-NNN.md, same numbering as the French version),
preambule.md and structure.md. LF line endings; README.md in the output folder is not touched.
"""
import argparse, hashlib, os, subprocess, sys, tempfile, urllib.request
URL = 'https://web.archive.org/web/20250930073622if_/https://www.assemblee-nationale.mg/wp-content/uploads/2019/08/Constitution-4eme-R%C3%A9publique_mg.pdf'
SHA = 'dc5feb4a17586b55c7d956dad4e98293884547b5b15257119d4e167bfb6ca52f'
ap = argparse.ArgumentParser(); ap.add_argument('--pdf'); ap.add_argument('--out', default='constitution/mg'); a = ap.parse_args()
tmp = tempfile.mkdtemp(); pdf = a.pdf or os.path.join(tmp, 'mg.pdf')
if not a.pdf:
    open(pdf, 'wb').write(urllib.request.urlopen(urllib.request.Request(URL, headers={'User-Agent': 'Mozilla/5.0'}), timeout=120).read())
assert hashlib.sha256(open(pdf, 'rb').read()).hexdigest() == SHA, 'source PDF changed'
lay = os.path.join(tmp, 'lay.txt'); subprocess.run(['pdftotext', '-layout', '-enc', 'UTF-8', pdf, lay], check=True)
here = os.path.dirname(os.path.abspath(__file__))
subprocess.run([sys.executable, '-I', '-X', 'utf8', os.path.join(here, 'mg_build.py'), lay, a.out], check=True)
