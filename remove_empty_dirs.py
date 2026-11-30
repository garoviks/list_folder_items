#!/usr/bin/env python3
"""Remove EMPTY folders under one folder. Dry-run by default.

A folder counts as empty only if it holds no files at all (hidden files such as .nomedia
count as files) and every folder inside it is also empty. Deletion uses os.rmdir, which
refuses to remove anything that is not empty, so no file can be lost.
The top folder itself is never removed.
"""
import argparse, os, sys

ap = argparse.ArgumentParser()
ap.add_argument('--top', default='/backups/3TB/bkp_surface_aug22/Pictures')
ap.add_argument('--delete', action='store_true', help='really remove (default is dry-run)')
a = ap.parse_args()

empty, kept = [], []
for dp, dns, fns in os.walk(a.top, topdown=False):
    if dp == a.top:
        continue
    if not fns and all(os.path.join(dp, d) in empty for d in dns):
        empty.append(dp)
    else:
        kept.append((dp, len(fns)))

print(f'Empty folders: {len(empty)} | folders with files (kept): {len(kept)}')
for p in sorted(empty):
    print('EMPTY ', os.path.relpath(p, a.top))
if not a.delete:
    print('DRY-RUN: nothing removed. Re-run with --delete to remove the EMPTY ones.')
    sys.exit(0)

removed = failed = 0
for p in empty:  # children come before parents
    try:
        os.rmdir(p)
        removed += 1
    except OSError as e:
        failed += 1
        print('NOT REMOVED', p, e)
print(f'Removed {removed}, not removed {failed}')
