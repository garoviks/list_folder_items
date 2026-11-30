#!/usr/bin/env python3
"""Read-only: compare LEFT with RIGHT comics folders. Writes comics_compare.csv.

Statuses for LEFT items:
  identical_in_right      a regular file with the same content already exists somewhere in RIGHT
  same_name_diff_content  same file name exists in RIGHT but content differs
  new                     nothing like it in RIGHT
  junk                    .DS_Store / ._ files
  symlink_fixable         symlink whose target exists once /Comics/2000AD/ is read as /Comics/2000AD prog/
  symlink_dead            symlink whose target cannot be found
"""
import os, hashlib, collections, csv, sys

L = sys.argv[1] if len(sys.argv) > 1 else '/home/nesha/Downloads/comics_download/Yearbooks & Specials'
R = '/mnt/extramedia/Comics/2000AD prog/2000AD (Specials, Annuals & Poster Progs + Extras)'
OUT = sys.argv[2] if len(sys.argv) > 2 else '/home/nesha/scripts/list_folder_items/comics_compare.csv'


def walk(base):
    for dp, dns, fns in os.walk(base):
        for f in fns:
            p = os.path.join(dp, f)
            yield p, os.path.relpath(p, base)


def sha(p):
    m = hashlib.sha1()
    with open(p, 'rb') as f:
        for c in iter(lambda: f.read(1 << 22), b''):
            m.update(c)
    return m.hexdigest()


bysize, byname = collections.defaultdict(list), collections.defaultdict(list)
for p, rel in walk(R):
    if os.path.islink(p):
        continue
    bysize[os.path.getsize(p)].append(p)
    byname[os.path.basename(p).lower()].append(p)

rows, cnt = [], collections.Counter()
for p, rel in walk(L):
    base = os.path.basename(p)
    if base in ('.DS_Store', '._.DS_Store') or base.startswith('._'):
        st, size, note = 'junk', 0, ''
    elif os.path.islink(p):
        tgt = os.readlink(p)
        fixed = tgt.replace('/Comics/2000AD/', '/Comics/2000AD prog/', 1)
        st = 'symlink_fixable' if os.path.exists(fixed) else 'symlink_dead'
        size, note = 0, tgt
        if st == 'symlink_fixable':
            note = fixed
    else:
        size = os.path.getsize(p)
        ident = ''
        cands = bysize.get(size, [])
        if cands:
            hp = sha(p)
            ident = next((q for q in cands if sha(q) == hp), '')
        if ident:
            st, note = 'identical_in_right', ident
        elif base.lower() in byname:
            st, note = 'same_name_diff_content', byname[base.lower()][0]
        else:
            st, note = 'new', ''
    cnt[st] += 1
    rows.append([st, size, rel, note])

with open(OUT, 'w', newline='') as fh:
    csv.writer(fh).writerows([['status', 'size', 'left_rel', 'right_match_or_link_target']] + rows)
print(dict(cnt))
print('size of new files: %.2f GB' % (sum(r[1] for r in rows if r[0] == 'new') / 1e9))
print('report:', OUT)
