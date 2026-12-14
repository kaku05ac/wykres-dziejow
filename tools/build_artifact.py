"""Builds the single-file version of the page for the claude.ai artifact: index.html with styles.css, data.js, i18n.js
and app.js inlined. Pictures, films, fonts and sounds stay separate files, published next to it.

    python3 tools/build_artifact.py [repo folder] <out.html>
"""
import os
import re
import sys

args = sys.argv[1:]
root = args[0] if len(args) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
out = args[-1]
read = lambda n: open(os.path.join(root, n), encoding='utf-8').read()
html = read('index.html')

css = read('styles.css')
html, n = re.subn(r'<link rel="stylesheet" href="styles\.css(\?v=[0-9a-f]+)?">', lambda m: '<style>\n' + css + '\n</style>', html)
assert n == 1, 'styles.css link not found'
for name in ['data.js', 'i18n.js', 'app.js']:
    js = read(name).replace('</script', '<\\/script')
    html, n = re.subn(r'<script src="' + re.escape(name) + r'(\?v=[0-9a-f]+)?"></script>', lambda m: '<script>\n' + js + '\n</script>', html)
    assert n == 1, name + ' script tag not found'
open(out, 'w', encoding='utf-8').write(html)
print(f'{out}: {len(html) / 1024:.0f} KB')
