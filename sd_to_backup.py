#!/usr/bin/env python3
"""Compare an SD card's photos/videos with a backup file list, copy only what is missing.

Dry-run by default: nothing is copied unless you pass --copy.
Never overwrites or deletes anything. The card is only read.

Rules (jpg, jpeg, mp4 only; hidden folders and Android/ are skipped):
  name+size found in backup list      -> already backed up, skipped
  name found, different size          -> needs_review/
  name not found                      -> copied to the destination (card folder names kept)
  anything under the card's top-level Sent/ -> needs_review/ (unless already backed up)
"""
import argparse, csv, os, shutil, sys
from collections import defaultdict

EXT = ('.jpg', '.jpeg', '.mp4')
SKIP_DIRS = {'android', '.android_secure'}
REVIEW_DIRS = {'sent'}  # top-level Sent/ on the card only

ap = argparse.ArgumentParser()
ap.add_argument('--card', default='/media/nesha/07D4-6A6B')
ap.add_argument('--index', default='/home/nesha/scripts/list_folder_items/bkp_media.txt',
                help='tab list: size, date, path (made with find -printf)')
ap.add_argument('--dest', default='/backups/3TB/Pics/Nesha A50 SD card 2026-11')
ap.add_argument('--report', default='/home/nesha/scripts/list_folder_items/sd_report.csv')
ap.add_argument('--copy', action='store_true', help='really copy (default is dry-run)')
a = ap.parse_args()

index = defaultdict(set)
with open(a.index, errors='replace') as fh:
    for line in fh:
        p = line.rstrip('\n').split('\t')
        if len(p) >= 3:
            index[os.path.basename(p[2]).lower()].add(int(p[0]))
print(f'Backup index: {sum(len(v) for v in index.values())} files from {a.index}')

rows, counts = [], defaultdict(int)
for dp, dns, fns in os.walk(a.card):
    dns[:] = [d for d in dns if not d.startswith('.') and d.lower() not in SKIP_DIRS]
    for fn in fns:
        if not fn.lower().endswith(EXT):
            continue
        src = os.path.join(dp, fn)
        rel = os.path.relpath(src, a.card)
        size = os.path.getsize(src)
        sizes = index.get(fn.lower())
        if sizes and size in sizes:
            status, target = 'already_backed_up', ''
        else:
            review = bool(sizes) or rel.split(os.sep)[0].lower() in REVIEW_DIRS
            status = 'needs_review' if review else 'copy'
            target = os.path.join(a.dest, 'needs_review' if review else '', rel)
        counts[status] += 1
        rows.append([status, size, rel, target])

with open(a.report, 'w', newline='') as fh:
    csv.writer(fh).writerows([['status', 'size', 'card_path', 'target']] + rows)
print('Result:', dict(counts), '| report:', a.report)

if not a.copy:
    print('DRY-RUN: nothing copied. Re-run with --copy to copy.')
    sys.exit(0)

done = skipped = failed = 0
for status, size, rel, target in rows:
    if not target:
        continue
    src = os.path.join(a.card, rel)
    if os.path.exists(target):
        skipped += 1
        continue
    try:
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.copy2(src, target)
        if os.path.getsize(target) != size:
            raise OSError('size differs after copy')
        done += 1
    except OSError as e:
        failed += 1
        print('FAILED', rel, e)
print(f'Copied {done}, skipped (already at target) {skipped}, failed {failed}')
