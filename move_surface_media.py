#!/usr/bin/env python3
"""Move the A50 phone media from the Surface backup into the A50 SD card folder.

Dry-run by default: nothing is moved unless you pass --move.
Moves only (same disk, so instant). Never overwrites, never deletes, leaves empty folders.
Every move is written to the log (old path -> new path), so it can be reversed.

Moves jpg/jpeg/mp4 files from these Surface folders, keeping the folder name and sub-folders:
  Camera Roll, WhatsApp Images, WhatsApp Video, WhatsApp Animated Gifs
Files that are NOT from the A50 stay where they are:
  *_iOS.* (iPhone), WIN_* (webcam), b<digits>.jpg
"""
import argparse, csv, os, re, sys
from collections import defaultdict

EXT = ('.jpg', '.jpeg', '.mp4')
FOLDERS = ['Camera Roll', 'WhatsApp Images', 'WhatsApp Video', 'WhatsApp Animated Gifs']
NOT_A50 = re.compile(r'(_iOS\.[^.]+$)|(^WIN_)|(^b\d+\.jpg$)', re.I)

ap = argparse.ArgumentParser()
ap.add_argument('--src', default='/backups/3TB/bkp_surface_aug22/Pictures')
ap.add_argument('--dest', default='/backups/3TB/Pics/Nesha A50 SD card 2026-11')
ap.add_argument('--log', default='/home/nesha/scripts/list_folder_items/surface_move_log.csv')
ap.add_argument('--move', action='store_true', help='really move (default is dry-run)')
a = ap.parse_args()

plan, counts = [], defaultdict(int)
for folder in FOLDERS:
    base = os.path.join(a.src, folder)
    if not os.path.isdir(base):
        print('MISSING folder:', base)
        continue
    for dp, _, fns in os.walk(base):
        for fn in fns:
            old = os.path.join(dp, fn)
            if not fn.lower().endswith(EXT):
                counts['left: other file type'] += 1
            elif NOT_A50.search(fn):
                counts['left: not from A50'] += 1
            else:
                new = os.path.join(a.dest, folder, os.path.relpath(old, base))
                if os.path.exists(new):
                    counts['left: target exists'] += 1
                else:
                    plan.append((old, new, os.path.getsize(old)))
                    counts['to move'] += 1

print(dict(counts), '| size to move: %.1f GB' % (sum(p[2] for p in plan) / 1e9))
if not a.move:
    print('DRY-RUN: nothing moved. Re-run with --move to move.')
    sys.exit(0)

done = failed = 0
with open(a.log, 'w', newline='') as fh:
    w = csv.writer(fh)
    w.writerow(['old_path', 'new_path'])
    for old, new, _ in plan:
        try:
            os.makedirs(os.path.dirname(new), exist_ok=True)
            os.rename(old, new)  # fails if not the same disk; never copies, never overwrites
            w.writerow([old, new])
            done += 1
        except OSError as e:
            failed += 1
            print('FAILED', old, e)
print(f'Moved {done}, failed {failed}. Log: {a.log}')
