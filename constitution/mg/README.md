# Lalàmpanorenan'ny Repoblikan'i Madagasikara, 11 Desambra 2010 (Malagasy)

Language: Malagasy (mg). The Malagasy text of the Constitution of the Republic of Madagascar (Fourth Republic) of 11 December 2010, the same text as the French version in the parent folder (`constitution/`), in force from 2010-12-11. The signature line of the text reads "Antananarivo, faha 17 novambra 2010" (the date of the referendum).

Source: edition of the Presidency of the Republic ("Fiadidian'ny Repoblika") published by the National Assembly, <https://www.assemblee-nationale.mg/wp-content/uploads/2019/08/Constitution-4eme-R%C3%A9publique_mg.pdf>. The site refuses automated requests; the file was read from the Internet Archive copy of 2025-09-30 (<https://web.archive.org/web/20250930073622if_/https://www.assemblee-nationale.mg/wp-content/uploads/2019/08/Constitution-4eme-R%C3%A9publique_mg.pdf>), retrieved 2026-12-11, sha256 `dc5feb4a17586b55c7d956dad4e98293884547b5b15257119d4e167bfb6ca52f`.

One file per provision, same numbering as the French version: `preambule.md` (Savaranonando), `art-001.md` to `art-168.md` (Andininy; Article 1 is "Andininy voalohany") and `structure.md` (Lohateny, Zana-dohateny and Toko headings with the first article under each). The article set equals the French one: 168 of 168.

Notes on the text:
- The source prints three article headings with a typo (`Adnininy 4`, `Anindiny 104`, `Andalana 119`); they are normalised to `Andininy`. Other misprints of the text (for example `fanomeaam-pahefana`) are kept.
- List items are separate lines where the source sets them apart. Line-end hyphens are kept when the hyphenated compound occurs mid-line elsewhere in the text, and for compounds that never occur mid-line (euphonic `m-`/`n-` and `ara-`, `an-`, `isam-` forms); otherwise the word is joined.
- Checked against the layout text of the same PDF: every word of the preamble and the 168 articles occurs in the output in the source order; no word of the output is absent from the source other than the added article labels.
- The `refondation-2025` folder of the parent holds decisions and opinions of the High Constitutional Court issued in French; they are not constitutional text and have no Malagasy version here.

Reproduce: `python -X utf8 tools/constitution/append_mg.py` (needs `pdftotext`).
