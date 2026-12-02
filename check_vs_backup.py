#!/usr/bin/env python3
"""Read-only: compare a file list from another machine with the backup file list.

check_list.txt : size<TAB>path          (made on blacmac with find + stat)
bkp_media.txt  : size<TAB>date<TAB>path (made on media)

Per local file:
  on_backup        same file name AND same size exists on the backup
  name_diff_size   same name exists on the backup but with a different size (needs a look)
  not_on_backup    name not found on the backup
Writes check_report.csv. Nothing is copied, moved or deleted.
"""
import collections, csv, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
LOCAL = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'check_list.txt')
BKP = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, 'bkp_media.txt')
OUT = sys.argv[3] if len(sys.argv) > 3 else os.path.join(HERE, 'check_report.csv')

bkp = collections.defaultdict(set)   # lower-case name -> {sizes}
with open(BKP, encoding='utf-8', errors='replace') as fh:
    for line in fh:
        parts = line.rstrip('\n').split('\t')
        if len(parts) >= 3 and parts[0].isdigit():
            bkp[os.path.basename(parts[2]).lower()].add(int(parts[0]))

rows, counts = [], collections.Counter()
with open(LOCAL, encoding='utf-8', errors='replace') as fh:
    for line in fh:
        size, _, path = line.rstrip('\n').partition('\t')
        if not size.isdigit():
            continue
        size = int(size)
        name = os.path.basename(path)
        sizes = bkp.get(name.lower())
        status = 'not_on_backup' if not sizes else ('on_backup' if size in sizes else 'name_diff_size')
        counts[status] += 1
        rows.append((status, size, name, path))

rows.sort(key=lambda r: (r[0], r[3]))
with open(OUT, 'w', newline='', encoding='utf-8') as fh:
    w = csv.writer(fh)
    w.writerow(['status', 'size', 'name', 'path'])
    w.writerows(rows)

total = sum(counts.values())
print(f'local files: {total}')
for k in ('on_backup', 'name_diff_size', 'not_on_backup'):
    print(f'  {k}: {counts[k]}')
by_ext = collections.Counter((os.path.splitext(r[2])[1].lower(), r[0]) for r in rows)
print('not_on_backup by extension:',
      sorted(((e, n) for (e, s), n in by_ext.items() if s == 'not_on_backup'), key=lambda x: -x[1])[:8])
print('report:', OUT)
