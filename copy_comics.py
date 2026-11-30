#!/usr/bin/env python3
"""Copy the agreed comics from LEFT into RIGHT (merged layout). Dry-run by default.

Never overwrites or deletes. LEFT is only read.
Two dead symlinks in RIGHT sit exactly where real files must go; with --apply they are
renamed with a "_" prefix (kept, not deleted) so the real file can take the name.
Near-duplicates (same issue, different scan) and duplicates inside LEFT are skipped.
"""
import argparse, os, shutil, sys

L = '/home/nesha/Downloads/comics_download/Yearbooks & Specials'
R = '/mnt/extramedia/Comics/2000AD prog/2000AD (Specials, Annuals & Poster Progs + Extras)'
Y = '2000AD Yearbooks & Specials (1977 - 2013)'
ALT = ' (alt scan)'

# left path (relative to LEFT) -> (destination folder relative to RIGHT, add_alt_suffix)
PLAN = {
    '2000AD Presents - Absalom - Ghosts of London(2012)(- Nem -).cbr': ('', False),
    '2000AD Festive Thrillpower 2017 (2017) (digital) (Minutemen-juvecube).cbr': ('', False),
    '2000AD Presents - Sci-Fi Thrillers (2013) (digital-HD) (Torquemada).cbr': ('', False),
    '2000AD Festive Thrillpower 2016 (2016) (juvecube).cbr': ('', False),
    '2000AD Presents - Scream & Misty Special (2017) (digital) (Torquemada).cbr': ('', False),
    '2000AD - Villains Takeover Special! (2019) (digital-Empire).cbr': ('', False),
    '2000 ADs Greatest - Celebrating Forty Years (2017) (digital).cbr': ('', False),
    '2000AD Summer Special 2015 (2015) (digital) (Minutemen-Thoth).cbr': ('', False),
    'Specials/2000AD Halloween Special (2009) (clickwheel).cbz': ('', False),
    'FCBD/2000AD (FCBD 2018) (c2c) (Minutemen-Enceladus).cbz': ('', False),
    'FCBD/2000AD (FCBD 2017) (scan) (TheMaseThing-DCP).cbr': ('', False),
    'FCBD/2000AD (FCBD 2014) (Team-DCP).cbr': ('', False),
    'FCBD/Judge Dredd Classics (FCBD 2013) (digital) (Minutemen-Thoth).cbr': ('', False),
    'FCBD/2000AD Judge Dredd Special (2012) (c2c) (FCBD) (Minutemen).cbr': ('', False),
    'Specials/Sci-Fi Special (1977-)/2000AD Sci-Fi Special 2019 (2019) (digital) (Minutemen-juvecube).cbr': ('', True),
    'Dan Dare - The 2000AD Years v01 (2015) (digital) (Minutmen-Bookworm).cbr': ('Related', False),
    'Specials/Winter Special (1988-)/2000AD Winter Special 1990.cbr': (f'{Y}/Specials (-JJ-)/2000AD Winter Special', True),
    'Annuals (1978-1995)/Judge Dredd/Judge Dredd Annual 1985.cbr': (f'{Y}/Judge Dredd Annuals (1981 - 1995)', False),
}
for f in sorted(os.listdir(os.path.join(L, 'Best of 2000AD Monthly'))):
    if not f.startswith('.') and not os.path.islink(os.path.join(L, 'Best of 2000AD Monthly', f)):
        PLAN[f'Best of 2000AD Monthly/{f}'] = ('Best of 2000AD Monthly', False)

ap = argparse.ArgumentParser()
ap.add_argument('--apply', action='store_true', help='really copy (default is dry-run)')
a = ap.parse_args()

jobs, problems = [], []
for rel, (dest_dir, alt) in PLAN.items():
    src = os.path.join(L, rel)
    name = os.path.basename(rel)
    if alt:
        stem, ext = os.path.splitext(name)
        name = stem + ALT + ext
    dst = os.path.join(R, dest_dir, name)
    if not os.path.isfile(src) or os.path.islink(src):
        problems.append(f'SOURCE MISSING/NOT A FILE: {rel}')
        continue
    note = ''
    if os.path.islink(dst):
        if os.path.exists(dst):
            problems.append(f'TARGET IS A LIVE LINK: {dst}')
            continue
        note = 'dead link at target will be renamed to _' + name
    elif os.path.exists(dst):
        problems.append(f'TARGET EXISTS: {dst}')
        continue
    jobs.append((src, dst, os.path.getsize(src), note))

total = sum(j[2] for j in jobs)
for src, dst, size, note in jobs:
    print(f'{size/1e6:7.1f} MB  {os.path.relpath(dst, R)}' + (f'   [{note}]' if note else ''))
print(f'\n{len(jobs)} files, {total/1e9:.2f} GB to copy; {len(problems)} problems')
for p in problems:
    print('PROBLEM', p)
if problems:
    sys.exit('Fix the problems first; nothing done.')
if not a.apply:
    print('DRY-RUN: nothing copied. Re-run with --apply to copy.')
    sys.exit(0)

done = failed = 0
for src, dst, size, note in jobs:
    try:
        d = os.path.dirname(dst)
        os.makedirs(d, exist_ok=True)
        if os.path.islink(dst):
            os.rename(dst, os.path.join(d, '_' + os.path.basename(dst)))
        shutil.copy2(src, dst)
        if os.path.getsize(dst) != size:
            raise OSError('size differs after copy')
        done += 1
    except OSError as e:
        failed += 1
        print('FAILED', src, e)
print(f'Copied {done}, failed {failed}')
