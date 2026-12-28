"""Rewrites the product table on docs/plan.html from docs/scenes/items.json and render/beauty_choices.json.
Run: python3 render/style_table.py"""
import json, html, re, pathlib
root = pathlib.Path(__file__).resolve().parent.parent
items = json.load(open(root / 'docs/scenes/items.json'))
ch = json.load(open(root / 'render/beauty_choices.json'))
MIX = {'cubes': ['left tower', 'right tower'], 'tablelamp': ['by the bed', 'on the dresser']}
NOT_LISTED = {'art': 'shown in the pictures, not on the shopping list'}
e = html.escape
money = lambda n: f"{n:,.2f} €"
rows, ordered, total = [], 0.0, 0.0

def line(title, o, qty, is_ordered, more):
    global ordered, total
    price = o['price'] * qty; total += price
    if is_ordered: ordered += price
    name = (f"{qty} × " if qty > 1 else '') + o['name']
    small = ' · '.join(x for x in [o.get('shop'), o.get('exact') or o.get('size'), o.get('note')] if x)
    link = f'<a href="{e(o["url"])}" rel="noopener">{e(name)}</a>' if o.get('url') else e(name)
    state = '<span class="done">ordered</span>' if is_ordered else 'to buy'
    rows.append(f'        <tr{" class=\"done\"" if is_ordered else ""}><td><b>{e(title)}</b></td><td>{link}<small>{e(small)}</small></td><td class="num">{money(price)}</td><td class="num">{state}</td></tr>')

for id, it in items.items():
    if not isinstance(it, dict) or not it.get('options') or it.get('status') in ('keep', 'idea'): continue
    idx = ch.get(id, -1 if it.get('status') == 'optional' else it.get('default', 0))
    idx2 = ch.get(id + ':2', idx)
    done = it.get('ordered', [])
    if id in NOT_LISTED or idx < 0:
        rows.append(f'        <tr class="opt"><td><b>{e(it["title"])}</b></td><td>{e(NOT_LISTED.get(id, "left out for now"))}</td><td class="num">–</td><td class="num"></td></tr>')
    elif id in MIX and idx2 != idx:
        for k, i in enumerate((idx, idx2)): line(f'{it["title"]} – {MIX[id][k]}', it['options'][i], 1, i in done, 0)
    else:
        o = it['options'][idx]; line(it['title'], o, o.get('qty', 1), idx in done, 0)

table = '\n'.join(['    <table class="buy">',
  '      <thead><tr><th>Piece</th><th>Chosen</th><th class="num">Price</th><th class="num">Status</th></tr></thead>',
  '      <tbody>', *rows, '      </tbody>',
  f'      <tfoot><tr class="sub"><td colspan="2">Ordered</td><td class="num">{money(ordered)}</td><td></td></tr>'
  f'<tr class="sub"><td colspan="2">Still to buy</td><td class="num">{money(total - ordered)}</td><td></td></tr>'
  f'<tr><td colspan="2">Total</td><td class="num">{money(total)}</td><td></td></tr></tfoot>',
  '    </table>'])
p = root / 'docs/plan.html'; s = p.read_text()
s, n = re.subn(r'    <table class="buy">.*?</table>', lambda m: table, s, flags=re.S)
assert n == 1
p.write_text(s)
print(f'ordered {ordered:.2f}  to buy {total - ordered:.2f}  total {total:.2f}')
