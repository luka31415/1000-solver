"""Generate the standalone browser interface from the precomputed tables."""
import base64
import json
from pathlib import Path
from solver import outcomes

ROOT = Path(__file__).resolve().parent
html = (ROOT / 'ui_template.html').read_text(encoding='utf-8')
for profile in ('core', 'basic'):
    data = base64.b64encode((ROOT / (profile + '.bin')).read_bytes()).decode('ascii')
    html = html.replace('__' + profile.upper() + '__', data)
html = html.replace('__EVENTS__', json.dumps([[]] + [outcomes(n) for n in range(1, 6)], separators=(',', ':')))
(ROOT / '1000-Solver.html').write_text(html, encoding='utf-8')
