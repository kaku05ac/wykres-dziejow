"""Cache busting: sets ?v=<first 8 hex of the file's md5> on the CSS and JS files that index.html loads.

    python3 tools/bump.py [repo folder]     (run before every commit that changes one of them)
"""
import hashlib
import os
import re
import sys

root = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
page = os.path.join(root, 'index.html')
html = open(page, encoding='utf-8').read()
for name in ['styles.css', 'data.js', 'i18n.js', 'app.js']:
    h = hashlib.md5(open(os.path.join(root, name), 'rb').read()).hexdigest()[:8]
    html, n = re.subn(r'((?:href|src)="' + re.escape(name) + r')(\?v=[0-9a-f]+)?"', lambda m: f'{m.group(1)}?v={h}"', html)
    if n != 1:
        sys.exit(f'{name}: expected one reference in index.html, found {n}')
open(page, 'w', encoding='utf-8').write(html)
print('versions updated')
