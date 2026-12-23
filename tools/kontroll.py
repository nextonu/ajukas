"""Kontrollib index.html ülesehitust ilma brauserita, et leht püsiks ühtlane.

Kasutus:  python -X utf8 tools/kontroll.py

Vaatab:
  - topelt-id-d ja katkised lehesisesed lingid (href="#...")
  - iga teema: vahekaardid ja paneelid on samas järjekorras; viimane vahekaart on „Viited”
    (pealkiri „Viited”, sees kast „Midagi puudu?”); lõpus on Testi ennast | Spikker | Viited
  - iga teema on oma aine lehel kaardina olemas ja iga aine on avalehel
  - TOOD: kuupäevad, topic ja link on korras; data-tood, data-kuni ja data-kp on korras
  - JS-is ei ole regexi lookbehind'i (vana iOS Safari ei tunne seda ja skript jääb pooleli)
Lõpetab koodiga 1, kui midagi on valesti.
"""
import collections, datetime, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
s = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
vead = []


def attr(tag, name):
    m = re.search(r'\s' + name + r'="([^"]*)"', tag)
    return m.group(1) if m else None


def tekst(x):
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', x)).replace(' ✓', '').strip()


def paev(x):
    try:
        datetime.date.fromisoformat(x)
        return True
    except (TypeError, ValueError):
        return False


html = re.sub(r'<script\b[^>]*>.*?</script>', '', s, flags=re.S)   # ainult HTML, skriptid välja

# --- id-d ja lehesisesed lingid ---
ids = re.findall(r'\sid="([^"]+)"', html)
for k, n in collections.Counter(ids).items():
    if n > 1:
        vead.append('topelt id: %s (%d korda)' % (k, n))
idset = set(ids)


def olemas(h):
    return h in ('', 'soovita') or h in idset or 'v-' + h in idset


lingid = set(re.findall(r'href="#([^"]*)"', html))
for h in sorted(lingid):
    if not olemas(h):
        vead.append('katkine link: #' + h)

# --- vaated ---
vm = list(re.finditer(r'<div class="view[^"]*" id="v-([\w-]+)"([^>]*)>', html))
vaade, vanem = {}, {}
for i, m in enumerate(vm):
    vaade[m.group(1)] = html[m.start():vm[i + 1].start() if i + 1 < len(vm) else len(html)]
    vanem[m.group(1)] = attr(m.group(2), 'data-parent')

n_tab = 0
for vid, par in vanem.items():
    if not par:
        continue
    v = vaade[vid]
    if par not in vaade or vanem[par]:
        vead.append('%s: data-parent="%s" ei ole aine leht' % (vid, par))
    elif 'href="#%s"' % vid not in vaade[par] and 'href="#%s"' % vid not in vaade.get('home', ''):  # Põhiteadmised on avalehel
        vead.append('%s: aine lehel „%s” ei ole selle teema kaarti' % (vid, par))
    tabs = [(attr(t, 'id'), attr(t, 'aria-controls'), tekst(lbl))
            for t, lbl in re.findall(r'(<button\b[^>]*\brole="tab"[^>]*>)(.*?)</button>', v, re.S)]
    paneelid = [(attr(p, 'id'), attr(p, 'aria-labelledby')) for p in re.findall(r'<section\b[^>]*\brole="tabpanel"[^>]*>', v)]
    n_tab += len(tabs)
    if not tabs:
        vead.append('%s: vahekaarte ei ole' % vid)
        continue
    if [t[1] for t in tabs] != [p[0] for p in paneelid]:
        vead.append('%s: paneelid ei ole samas järjekorras nagu vahekaardid' % vid)
    for tid, pid, lbl in tabs:
        if tid != 't-' + str(pid):
            vead.append('%s: vahekaardi „%s” id peab olema t-%s' % (vid, lbl, pid))
    for pid, lab in paneelid:
        if lab != 't-' + str(pid):
            vead.append('%s: paneeli %s aria-labelledby peab olema t-%s' % (vid, pid, pid))
    nimed = [t[2] for t in tabs]
    if nimed[-1] != 'Viited':
        vead.append('%s: viimane vahekaart peab olema „Viited”, on „%s”' % (vid, nimed[-1]))
    else:
        a = v.find('id="%s"' % tabs[-1][1], v.find('role="tabpanel"'))
        osa = v[a:v.find('<section', a + 1) if v.find('<section role="tabpanel"', a + 1) > 0 else len(v)]
        h2 = re.search(r'<h2[^>]*>(.*?)</h2>', osa, re.S)
        if not h2 or tekst(h2.group(1)) != 'Viited':
            vead.append('%s: Viidete pealkiri (h2) peab olema „Viited”' % vid)
        if 'href="#soovita"' not in osa:
            vead.append('%s: Viidetes puudub kast „Midagi puudu?” (link #soovita)' % vid)
    ootus = [x for x in ('Testi ennast', 'Spikker') if x in nimed] + ['Viited']
    if nimed[-len(ootus):] != ootus:
        vead.append('%s: vahekaartide lõpp peab olema %s, on %s' % (vid, ' | '.join(ootus), ' | '.join(nimed[-len(ootus):])))

kodu = vaade.get('home', '')
for a in sorted(set(p for p in vanem.values() if p)):
    if 'href="#%s"' % a not in kodu:
        vead.append('aine „%s” ei ole avalehel' % a)

# --- TOOD ja ajaga seotud märgendid ---
m = re.search(r'var TOOD = (\[.*?\]);\n', s, re.S)
tood = json.loads(m.group(1)) if m else []
if not m:
    vead.append('TOOD massiivi ei leitud')
tid = collections.Counter(x['id'] for x in tood if x.get('id'))
for x in tood:
    nimi = '%s %s' % (x.get('d'), x.get('mis'))
    if not paev(x.get('d')):
        vead.append('TOOD: vigane kuupäev: ' + nimi)
    if not x.get('aine') or not x.get('mis'):
        vead.append('TOOD: puudub aine või mis: ' + nimi)
    if x.get('topic') and 'v-' + x['topic'] not in idset:
        vead.append('TOOD: topic „%s” ei ole olemas: %s' % (x['topic'], nimi))
    if x.get('link') and not (x['link'].startswith('#') and olemas(x['link'][1:])):
        vead.append('TOOD: link „%s” ei vii kuhugi: %s' % (x['link'], nimi))
for k, n in tid.items():
    if n > 1:
        vead.append('TOOD: id „%s” on %d korda' % (k, n))
for k in sorted(set(re.findall(r'data-tood="([^"]*)"', html))):
    if k not in tid:
        vead.append('data-tood="%s": sellise id-ga tööd TOODis ei ole' % k)
for nimi in ('data-kuni', 'data-kp'):
    for k in sorted(set(re.findall(nimi + r'="([^"]*)"', html))):
        if not paev(k):
            vead.append('%s="%s" ei ole kuupäev kujul AAAA-KK-PP' % (nimi, k))

# --- JS ---
for i, rida in enumerate(s.split('\n'), 1):
    if re.search(r'\(\?<[=!]', rida):
        vead.append('rida %d: regexi lookbehind (?<= või ?<!), vana iOS Safari jääb selle peale seisma' % i)

if vead:
    print('VIGU %d:' % len(vead))
    for x in vead:
        print('  ' + x)
    sys.exit(1)
print('OK: %d teemat, %d vahekaarti, %d lehesisest linki, %d tööd' % (sum(1 for p in vanem.values() if p), n_tab, len(lingid), len(tood)))
