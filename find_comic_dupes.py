#!/usr/bin/env python3
"""Read-only: find duplicate comics under one folder and write a tick-box HTML page.

Two files are in the same group when
  - their content is identical (same size and SHA-1), or
  - they are the same issue: same name once (...) and [...] tags, case, punctuation and
    number padding are ignored (e.g. "Terminal 005 (2026) (Series)..." and "Terminal 005 (2026) (digital)...").
The page pre-ticks the BIGGER file(s) of each group as the suggested delete; nothing is deleted
by this script. Selections are copied from the page and sent back; files are then renamed with
a "_" prefix, never deleted.
"""
import hashlib, html, json, os, re, sys, collections, unicodedata

BASE = sys.argv[1] if len(sys.argv) > 1 else '/home/nesha/Downloads/comics_download'
OUT = sys.argv[2] if len(sys.argv) > 2 else '/home/nesha/scripts/list_folder_items/comics_dupes.html'
EXT = ('.cbr', '.cbz', '.pdf', '.epub')


def _clean(name):
    name = unicodedata.normalize('NFKD', name).encode('ascii', 'ignore').decode()
    name = re.sub(r'\((book|vol|volume|part|season)\b([^)]*)\)', r' \1 \2 ', name, flags=re.I)  # keep "(Book 02)"
    name = re.sub(r'\([^)]*\)|\[[^\]]*\]', ' ', name).lower().replace('&', ' and ')
    name = re.sub(r"[^a-z0-9 ]+", ' ', name.replace("'", ''))
    name = re.sub(r'\d+', lambda m: str(int(m.group())), name)
    return re.sub(r'^(the|a) ', '', ' '.join(name.split()))


def norm(path):
    name = _clean(os.path.splitext(os.path.basename(path))[0])
    if len(re.findall(r'[a-z]', name)) < 3:   # generic names like "01": use the folder name too
        name = _clean(os.path.basename(os.path.dirname(path))) + ' ' + name
    return name


def sha1(p):
    m = hashlib.sha1()
    with open(p, 'rb') as f:
        for c in iter(lambda: f.read(1 << 22), b''):
            m.update(c)
    return m.hexdigest()


files = []
for dp, _, fns in os.walk(BASE):
    for f in fns:
        p = os.path.join(dp, f)
        if f.lower().endswith(EXT) and not os.path.islink(p):
            files.append(p)
size = {p: os.path.getsize(p) for p in files}

parent = {p: p for p in files}
def find(x):
    while parent[x] != x:
        parent[x] = parent[parent[x]]
        x = parent[x]
    return x
def union(a, b):
    parent[find(a)] = find(b)

by_key = collections.defaultdict(list)
for p in files:
    by_key[norm(p)].append(p)
for ps in by_key.values():
    for q in ps[1:]:
        union(ps[0], q)

by_size = collections.defaultdict(list)
for p in files:
    by_size[size[p]].append(p)
digest = {}
for s, ps in by_size.items():
    if len(ps) > 1 and s > 0:
        by_hash = collections.defaultdict(list)
        for p in ps:
            digest[p] = sha1(p)
            by_hash[digest[p]].append(p)
        for qs in by_hash.values():
            for q in qs[1:]:
                union(qs[0], q)

comps = collections.defaultdict(list)
for p in files:
    comps[find(p)].append(p)

groups = []
for ps in comps.values():
    if len(ps) < 2:
        continue
    ps.sort(key=lambda p: (-size[p], len(p), p))          # biggest first
    smallest = min(size[p] for p in ps)
    ident = len({digest.get(p, p) for p in ps}) == 1 and all(p in digest for p in ps)
    tie = all(size[p] == size[ps[0]] for p in ps)
    rows = []
    for i, p in enumerate(ps):
        suggest = (i < len(ps) - 1) if tie else (size[p] > smallest)   # tie: keep the last one
        rows.append({'rel': os.path.relpath(p, BASE), 'size': size[p], 'tick': suggest})
    groups.append({'title': norm(ps[-1]), 'kind': 'identical' if ident else 'same issue',
                   'files': rows})
groups.sort(key=lambda g: (g['kind'] != 'identical', g['title']))

data = {'base': BASE, 'groups': groups, 'scanned': len(files)}
print(f"scanned {len(files)} comic files; {len(groups)} duplicate groups "
      f"({sum(g['kind']=='identical' for g in groups)} identical, "
      f"{sum(g['kind']!='identical' for g in groups)} same issue); "
      f"suggested to delete: {sum(r['tick'] for g in groups for r in g['files'])} files, "
      f"{sum(r['size'] for g in groups for r in g['files'] if r['tick'])/1e9:.2f} GB")

TEMPLATE = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'comics_dupes_template.html'),
                encoding='utf-8').read()
page = TEMPLATE.replace('/*DATA*/', 'const DATA = ' + json.dumps(data).replace('</', '<\\/') + ';')
with open(OUT, 'w', encoding='utf-8') as fh:
    fh.write(page)
print('page:', OUT)
