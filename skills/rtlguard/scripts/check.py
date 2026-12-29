"""RTLGuard. MIT, RAMZISS. Local checks for English and Arabic web releases."""
import argparse
from collections import Counter
from html import escape
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys

LIMIT = 2_000_000
IDENT = r'[A-Za-z_][A-Za-z0-9_.-]*'
TOKEN = re.compile(r'\{\{\s*'+IDENT+r'\s*\}\}|\$?\{'+IDENT+r'\}|%(?:\d+\$)?[sdfi]')
CONTROL = re.compile('[\u202a-\u202e\u2066-\u2069\u200e\u200f\u061c]')
PHYSICAL = re.compile(r'(?:^|[;{])\s*((?:(?:margin|padding|border)-)?(?:left|right)(?:-(?:color|width|style))?|text-align|float|clear)\s*:\s*([^;}]+)', re.I | re.M)


def read(path, extensions):
    p = Path(path)
    if p.suffix.lower() not in extensions or p.is_symlink() or not p.is_file():
        raise ValueError('Expected a regular file with suffix ' + ', '.join(extensions))
    with p.open('rb') as stream:
        raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError('File exceeds 2 MB')
    return raw.decode('utf-8-sig')


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate JSON key. Resolve duplicates before comparing.')
        result[key] = value
    return result


def catalog(path):
    root = json.loads(read(path, ['.json']), object_pairs_hook=unique)
    if not isinstance(root, dict) or not root:
        raise ValueError('Use a nonempty JSON object of strings.')
    out = {}

    def walk(node, pointer):
        if isinstance(node, dict) and node:
            for k, v in node.items():
                walk(v, pointer + '/' + k.replace('~', '~0').replace('/', '~1'))
        elif isinstance(node, str):
            pointer.encode('utf-8')
            node.encode('utf-8')
            out[pointer] = node
        else:
            raise ValueError('Only strings and nonempty nested objects are supported.')
    walk(root, '')
    return out


def tokens(s):
    return Counter(re.sub(r'\s+', '', x) for x in TOKEN.findall(s.replace('%%', '')))


def unsupported(s):
    return bool(re.search(r'[{}]', TOKEN.sub('', s)))


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.root = None
        self.line = 1

    def handle_starttag(self, tag, attrs):
        if tag == 'html' and self.root is None:
            self.root = dict(attrs)
            self.line = self.getpos()[0]


def audit(source, target, pages=(), styles=()):
    findings = []

    def add(code, where, fix, level='error'):
        findings.append(dict(level=level, code=code, where=where, fix=fix))

    for k in sorted(source.keys() | target.keys()):
        if k not in target:
            add('missing', k, 'Add the Arabic key and translate its value.')
            continue
        if k not in source:
            add('extra', k, 'Check whether this Arabic-only key is intentional.', 'review')
            continue
        a, b = source[k], target[k]
        if not b.strip():
            add('empty', k, 'Provide a nonempty Arabic value.')
            continue
        if unsupported(a) or unsupported(b):
            add('complex-message', k, 'Check this brace or ICU expression manually.', 'review')
        elif tokens(a) != tokens(b):
            missing, extra = tokens(a)-tokens(b), tokens(b)-tokens(a)
            changes = [verb + ' ' + ', '.join(sorted(items.elements()))
                       for verb, items in [('Restore', missing), ('Review unexpected', extra)] if items]
            add('placeholder', k, '. '.join(changes) + '. Preserve counts and spelling.')
        elif re.findall(r'%[sdfi]', a.replace('%%','')) != re.findall(r'%[sdfi]', b.replace('%%','')):
            add('argument-order', k, 'Preserve the order of unnumbered printf arguments.')
        if a.strip() == b.strip() and re.search('[a-zA-Z]', TOKEN.sub('', a)):
            add('unchanged', k, 'Check whether this is an intentional brand name.', 'review')
        if CONTROL.search(b):
            add('direction-control', k, 'Review embedded Unicode direction controls.', 'review')

    for p in pages:
        page = Page()
        page.feed(read(p, ['.html', '.htm']))
        page.close()
        where = f'{Path(p).name}:{page.line}'
        if page.root is None:
            add('fragment', where, 'Check the parent document or rendered application.', 'review')
            continue
        if (page.root.get('dir') or '').lower() != 'rtl':
            add('direction', where, 'Set dir="rtl" on the Arabic html element.')
        if (page.root.get('lang') or '').lower().split('-')[0] != 'ar':
            add('language', where, 'Set lang="ar" or an Arabic region tag.')
    for p in styles:
        css = read(p, ['.css'])
        css = re.sub(r'/\*.*?\*/|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'',
                     lambda m: re.sub('[^\n]', ' ', m[0]), css, flags=re.S)
        line, last = 1, 0
        for m in PHYSICAL.finditer(css):
            prop, val = (x.lower().strip() for x in m.groups())
            line += css.count('\n', last, m.start(1))
            last = m.start(1)
            if prop in ('text-align','float','clear') and not re.match(r'(left|right)\b', val):
                continue
            if prop == 'text-align':
                idea = 'text-align: start or end'
            elif prop in ('float','clear'):
                idea = prop + ': inline-start or inline-end'
            else:
                idea = prop.replace('left','inline-start').replace('right','inline-end')
                if idea.startswith('inline-'):
                    idea = 'inset-' + idea
            add('physical-css', f'{Path(p).name}:{line}', f'Review {prop}. If it should mirror, consider {idea} for an LTR source design.', 'review')
    totals = Counter(i['level'] for i in findings)
    return dict(source_keys=len(source), target_keys=len(target), errors=totals['error'],
                reviews=totals['review'], findings=findings)


def safe(s):
    return CONTROL.sub(lambda m: f'[U+{ord(m[0]):04X}]', str(s))


def report(result, source, target):
    def esc(x):
        return escape(safe(x))
    cards = ''.join(f'<section class="{i["level"]}"><b>{esc(i["code"])}</b> · <code>{esc(i["where"])}</code><div>{esc(i["fix"])}</div></section>'
                    for i in result['findings'])
    rows = ''.join(f'<article><code>{esc(k)}</code><div>{esc(source.get(k,"—"))}</div><div lang="ar" dir="rtl">{esc(target.get(k,"—"))}</div></article>'
                   for k in sorted(source.keys() | target.keys()))
    return """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>RTLGuard • Arabic release check</title><style>
*{box-sizing:border-box}body{margin:auto;max-width:930px;padding:5vw 4vw;color:#201f22;background:#f8f7f4;font:16px/1.55 system-ui,sans-serif;overflow-wrap:anywhere}
header{background:#151519;color:white;padding:28px;border-radius:18px}
small{letter-spacing:2px;font-weight:700}strong{color:#ff7883}h1{line-height:1.12;font-size:clamp(25px,5vw,44px);margin:18px 0}
section,article{padding:14px 18px;background:white;margin:9px 0;border-radius:9px}
section{border-left:4px solid #bd1735}section.review{border-color:#cd891e}code{color:#67636b;unicode-bidi:isolate}
article{display:grid;grid-template-columns:1fr 1fr;gap:10px}article code{grid-column:1/-1}article div{white-space:pre-wrap}div[lang]{font-size:19px}
@media(max-width:500px){article{display:block}article div{margin:7px 0}}
</style><header><small>RTLGUARD &nbsp; / &nbsp; RAMZISS</small><h1>Arabic release check</h1>""" + (
        f'<strong>{result["errors"]} errors</strong> &nbsp; · &nbsp; {result["reviews"]} to review &nbsp; · &nbsp; {len(source)} source keys</header>'
        '<h2>Findings</h2>' + (cards or '<p>No findings in the supplied inputs.</p>') +
        '<h2>English and Arabic</h2>' + rows +
        '<footer>Static checks only. Confirm meaning and layout in the running app. Direction controls are shown as labels.</footer></html>')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('english')
    p.add_argument('arabic')
    p.add_argument('--html', action='append', default=[])
    p.add_argument('--css', action='append', default=[])
    p.add_argument('--json', action='store_true')
    p.add_argument('--strict', action='store_true')
    p.add_argument('--report', help='New local HTML file, including translation text')
    args = p.parse_args()
    try:
        a, b = catalog(args.english), catalog(args.arabic)
        result = audit(a, b, args.html, args.css)
        if args.report:
            dest = Path(args.report)
            if dest.suffix.lower() != '.html':
                raise ValueError('Report filename must end in .html')
            with dest.open('x', encoding='utf-8') as f:
                f.write(report(result, a, b))
    except (ValueError, OSError, RecursionError) as exc:
        p.error(ascii(str(exc)))
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f'RTLGuard | {result["errors"]} errors | {result["reviews"]} to review')
        for i in result['findings']:
            print(i['level'], i['code'], ascii(i['where']), i['fix'])
    return int(result['errors'] > 0 or (args.strict and result['reviews'] > 0))


if __name__ == '__main__':
    raise SystemExit(main())
