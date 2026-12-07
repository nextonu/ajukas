"""Kontrollib, kas TOODi („Järgmised tööd”) kuupäevadel on klassil 11-J selle aine tund päriselt tunniplaanis.

Miks: tunniplaan muutub nädaliti (nt 7.–11.12 oli esmaspäev mentorpäev ja teisipäeval polnud
kirjandust), aga TOODi kuupäev pandi eelmise nädala järgi. See skript võtab iga töö jaoks
SELLE nädala tunniplaani Edupage'ist. Kui nädala tunniplaani veel pole, jääb töö kontrollimata
(kontrollitakse uuesti, kui kool selle avaldab: tunniplaan.yml käivitab skripti).

  python -X utf8 tools/toodkontroll.py            prindi tulemus (väljumiskood 1, kui midagi ei klapi)
  python -X utf8 tools/toodkontroll.py --discord  saada vead ka Discordi (DISCORD_WEBHOOK keskkonnas)

TOODi kirjes:
  "kodus": true          töö ei ole tunni ajal (tähtaeg, esitamine Teamsis jms): ei kontrollita
  "tund": "eesti keel"   millise aine tunnis töö on, kui see ei ole sama mis "aine"
"""
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

KLASS = '11-J'
BASE = 'https://perg.edupage.org/timetable/server/'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAEVAD = ['E', 'T', 'K', 'N', 'R', 'L', 'P']
# TOODi aine -> sõnad, mida Edupage'i aine nimes otsida (väikeste tähtedega)
SOBIB = {
    'kirjandus': ['kirjandus', 'eesti keel'],   # sama õpetaja, kontroll võib tulla kummaski tunnis
    'eesti keel': ['eesti keel', 'kirjandus'],
    'keemia': ['keemia', 'loodus'],
    'füüsika': ['füüsika', 'loodus'],
    'bioloogia': ['bioloogia', 'loodus'],
    'geograafia': ['geograafia', 'loodus'],
}


def call(func, args):
    req = urllib.request.Request(
        f'{BASE}{func.split(".")[0]}.js?__func={func.split(".")[1]}',
        data=json.dumps({'__args': args, '__gsh': '00000000'}).encode(),
        headers={'Content-Type': 'application/json', 'User-Agent': 'Mozilla/5.0 (Ajukas tööde kuupäevade kontroll)'})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)['r']
        except (urllib.error.URLError, TimeoutError, ConnectionError, ValueError, KeyError):
            if attempt == 2:
                raise
            time.sleep(10 * (attempt + 1))


def tood():
    s = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    m = re.search(r'var TOOD = (\[.*?\]);\n', s)
    return json.loads(m.group(1))


def nadalad(year):
    """Avaldatud nädalate tunniplaanid: [(algus, num, nimi)]. Ainult need, mille nimi algab kuupäevaga."""
    reg = call('ttviewer.getTTViewerData', [None, year])['regular']
    out = []
    for t in reg['timetables']:
        if t.get('hidden'):
            continue
        m = re.match(r'\s*(\d{1,2})\.\s*(\d{1,2})', t.get('text') or '')
        if not m:
            continue
        d, mo = int(m.group(1)), int(m.group(2))
        try:
            out.append((dt.date(year if mo >= 8 else year + 1, mo, d), t['tt_num'], t['text']))
        except ValueError:
            pass
    return out


_cache = {}


def tunnid(num):
    """{nädalapäev: set(aine nimed väikeste tähtedega)} klassile KLASS."""
    if num in _cache:
        return _cache[num]
    d = call('regulartt.regularttGetData', [None, num])
    T = {t['id']: {r['id']: r for r in t.get('data_rows', [])} for t in d['dbiAccessorRes']['tables']}
    cid = [k for k, c in T['classes'].items() if c['name'] == KLASS][0]
    out = {}
    for card in T['cards'].values():
        les = T['lessons'].get(card['lessonid'])
        if not les or cid not in les['classids'] or not card.get('days'):
            continue
        nimi = T['subjects'][les['subjectid']]['name'].strip().lower()
        for i, ch in enumerate(card['days']):
            if ch == '1':
                out.setdefault(i, set()).add(nimi)
    _cache[num] = out
    return out


def main():
    today = dt.datetime.now(dt.timezone(dt.timedelta(hours=2))).date()
    year = today.year if today.month >= 8 else today.year - 1
    weeks = nadalad(year)
    vead, korras, ootel = [], [], []
    for t in sorted(tood(), key=lambda x: x['d']):
        d = dt.date.fromisoformat(t['d'])
        if d < today or t.get('kodus'):
            continue
        nimi = f"{PAEVAD[d.weekday()]} {d.day}.{d.month} {t['aine']}: {t['mis']}"
        sobivad = [w for w in weeks if w[0] <= d < w[0] + dt.timedelta(days=7)]
        if not sobivad:
            ootel.append(nimi)
            continue
        algus, num, text = max(sobivad)
        paev = tunnid(num).get(d.weekday(), set())
        aine = (t.get('tund') or t['aine']).lower()
        otsi = SOBIB.get(aine, [aine])
        if any(o in s for s in paev for o in otsi):
            korras.append(nimi)
        else:
            vead.append(f"{nimi}\n    sel päeval tunnid: {', '.join(sorted(paev)) or 'tunde pole'} (nädal {text})")
    for n in korras:
        print('OK  ', n)
    for n in ootel:
        print('OOTEL', n, '(nädala tunniplaani pole veel)')
    for n in vead:
        print('VALE', n)
    if vead and '--discord' in sys.argv and os.environ.get('DISCORD_WEBHOOK', '').strip():
        sisu = '⚠️ **Ajukas: tööde kuupäevad ei klapi tunniplaaniga**\n' + '\n'.join('• ' + v for v in vead)
        req = urllib.request.Request(os.environ['DISCORD_WEBHOOK'].strip(),
                                     data=json.dumps({'content': sisu[:1900], 'allowed_mentions': {'parse': []}}).encode(),
                                     headers={'Content-Type': 'application/json', 'User-Agent': 'Ajukas-teavitaja'})
        urllib.request.urlopen(req, timeout=30).read()
        print('saadetud Discordi')
    return 1 if vead else 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as e:  # Edupage maas: ära märgi tööd ebaõnnestunuks
        print(f'::warning::Tööde kuupäevi ei õnnestunud kontrollida ({e}).')
        sys.exit(0)
