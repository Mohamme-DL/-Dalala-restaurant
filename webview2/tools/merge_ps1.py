#!/usr/bin/env python3
"""merge_ps1.py <repo> <base-ref> <packaged.ps1>: 3-way merge of the repo's ps1 changes since base-ref into the packaged ps1."""
import os, subprocess, sys, tempfile, codecs
repo, ref, target = sys.argv[1:]
norm = lambda b: b.replace(codecs.BOM_UTF8, b'', 1).replace(b'\r\n', b'\n')
raw = open(target, 'rb').read()
base = subprocess.check_output(['git', '-C', repo, 'show', ref + ':webview2/DalalaRestaurant.ps1'])
new = open(os.path.join(repo, 'webview2/DalalaRestaurant.ps1'), 'rb').read()
d = tempfile.mkdtemp(); names = []
for n, b in (('packaged', raw), ('base', base), ('new', new)):
    p = os.path.join(d, n); open(p, 'wb').write(norm(b)); names.append(p)
r = subprocess.run(['git', 'merge-file', '-p'] + names, capture_output=True)
if r.returncode: sys.exit('merge_ps1: conflict while merging DalalaRestaurant.ps1')
out = r.stdout
if b'\r\n' in raw: out = out.replace(b'\n', b'\r\n')
open(target, 'wb').write((codecs.BOM_UTF8 if raw.startswith(codecs.BOM_UTF8) else b'') + out)
