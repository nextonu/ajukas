"""Kontrollib PERG-i Edupage'ist, mis on kõige uuem tunniplaan, ja kirjutab selle faili tunniplaan.json.

Leht ise ei saa Edupage'ist andmeid küsida (Edupage ei luba teistelt lehtedelt päringuid),
seega teeb seda GitHub Actions iga paari tunni tagant (.github/workflows/tunniplaan.yml).
Käsitsi: python tools/tunniplaan.py
"""
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

BASE = 'https://perg.edupage.org/timetable/server/'
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tunniplaan.json')
TUNNID = os.path.join(os.path.dirname(OUT), 'tunnid.json')


def tunnid(data, num, datefrom):
    """Kõigi klasside nädala tunnid koos ruumidega faili tunnid.json (seda loevad leht ja tools/tunniteade.py).

    klassid[klass] = {'v': valikud, 'n': {rühm: viimane nädal, kus seda nähti}, 'p': 5 päeva}; valik = rühmad, millest õpilane käib ühes.
    Tund: p = mitmes, s = aine, g = rühmad ([] = terve klass), r = ruum ('' = ruumi pole kirjas), m = ainult sellele matemaatikale (KÕR).
    Mitme tunni pikkune tund on kirjas igas tunnis. Terve päeva sündmusi ilma ruumita (vaheaeg, mentorpäev) ei panda.
    """
    T = {t['id']: {r['id']: r for r in t.get('data_rows', [])} for t in data['dbiAccessorRes']['tables']}
    per = sorted(T['periods'].values(), key=lambda p: int(p['period']))

    def aine(x):
        x = re.sub(r'^G\d\s+', '', x.strip()).strip()
        return x[:1].upper() + x[1:]

    def ryhm(x):  # „MG19” ja „Mentorgrupp 19” on sama rühm
        x = re.sub(r'^MG\s*(\d+)$', r'Mentorgrupp \1', re.sub(r'\s+', ' ', x.strip()))
        x = re.sub(r'^e\.\s?k\.?\s+teise keelena$', 'Eesti keel teise keelena', x, flags=re.I)
        return re.sub(r'\bmatem\b', 'matemaatika', x)

    def ruum(x):  # „234-muusika” → „234”, „võimla1” → „Võimla 1”
        x = x.strip().rstrip('*')
        m = re.match(r'\d+', x)
        if m:
            return m.group(0)
        x = re.sub(r'(\D)(\d+)$', r'\1 \2', x)
        return x[:1].upper() + x[1:]

    num_key = lambda g: [int(y) if y.isdigit() else y.lower() for y in re.split(r'(\d+)', g)]
    klassid = {c['name']: {'id': k, 'div': {}, 'p': [[] for _ in range(5)]} for k, c in T['classes'].items() if re.match(r'(1[0-2]-|KÕR)', c['name'])}
    by_id = {v['id']: v for v in klassid.values()}
    for card in T['cards'].values():
        les = T['lessons'].get(card['lessonid'])
        if not les or not card.get('days') or not card.get('period'):
            continue
        room = ', '.join(ruum(T['classrooms'][r]['short']) for r in card.get('classroomids', []) if r in T['classrooms'])
        for cid in les['classids']:
            k = by_id.get(cid)
            pikkus = int(les.get('durationperiods') or 1)
            if not k or (pikkus > 3 and not room):
                continue
            gs = [T['groups'][g] for g in les['groupids'] if g in T['groups'] and T['groups'][g].get('classid') == cid]
            names = []
            if gs and not any(g.get('entireclass') for g in gs):
                names = sorted({ryhm(g['name']) for g in gs}, key=num_key)
                for g in gs:
                    k['div'].setdefault(g.get('ascttdivision'), set()).add(ryhm(g['name']))
            tund = {'s': aine(T['subjects'][les['subjectid']]['name']), 'g': names, 'r': room}
            m = re.search(r'(kitsas|lai) matemaatika', tund['s'], re.I)
            if m and names and not any('matem' in n for n in names):
                # KÕR: kitsas ja lai matemaatika on samas rühmas, seega on see omaette valik
                tund['m'] = m.group(1).capitalize() + ' matemaatika'
                k['div'].setdefault('matemaatika', set()).update(('Kitsas matemaatika', 'Lai matemaatika'))
            for i, ch in enumerate(card['days'][:5]):
                if ch == '1':
                    k['p'][i].extend({'p': p, **tund} for p in range(int(card['period']), min(int(card['period']) + pikkus, len(per) + 1)))
    old = None
    if os.path.exists(TUNNID):
        with open(TUNNID, encoding='utf-8') as f:
            old = json.load(f)
    nadal = datefrom or dt.date.today().isoformat()
    piir = (dt.date.fromisoformat(nadal) - dt.timedelta(days=35)).isoformat()
    out = {'num': num, 'datefrom': datefrom, 'ajad': [[p['starttime'], p['endtime']] for p in per], 'klassid': {}}
    for name in sorted(klassid):
        k = klassid[name]
        seen = {g: nadal for div in k['div'].values() for g in div}
        # lühikesel nädalal pole kõiki rühmi tunniplaanis: hoia viimase 5 nädala omad alles, et valikud ei kaoks
        vana = ((old or {}).get('klassid') or {}).get(name) or {}
        for i, v in enumerate(vana.get('v') or []):
            keep = {g for g in v if g in seen or vana.get('n', {}).get(g, nadal) >= piir}
            if keep:
                k['div']['vana%d' % i] = keep
                for g in keep:
                    seen.setdefault(g, vana.get('n', {}).get(g, nadal))
        valikud = []  # sama rühm võib olla mitmes jaotuses (mentorgrupp ja kehaline): liida need üheks valikuks
        for div in k['div'].values():
            div = set(div)
            for v in [v for v in valikud if v & div]:
                div |= v
                valikud.remove(v)
            valikud.append(div)
        for d in k['p']:
            d.sort(key=lambda x: (x['p'], x['g'], x['s'], x['r']))
        out['klassid'][name] = {'v': sorted((sorted(v, key=num_key) for v in valikud), key=lambda v: str(v[0])), 'n': dict(sorted(seen.items())), 'p': k['p']}
    if old != out:
        with open(TUNNID, 'w', encoding='utf-8') as f:
            json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
        print('tunnid.json uuendatud:', len(out['klassid']), 'klassi, nädal', num)


def call(func, args):
    req = urllib.request.Request(
        f'{BASE}{func.split(".")[0]}.js?__func={func.split(".")[1]}',
        data=json.dumps({'__args': args, '__gsh': '00000000'}).encode(),
        headers={'Content-Type': 'application/json', 'User-Agent': 'Mozilla/5.0 (Ajukas tunniplaani kontroll)'})
    # Edupage vastab GitHubi serveritele vahel aeglaselt või veaga: proovi kuni 3 korda
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)['r']
        except (urllib.error.URLError, TimeoutError, ConnectionError, ValueError, KeyError) as e:
            if attempt == 2:
                raise
            print(f'Edupage ei vastanud ({e}), proovin uuesti…')
            time.sleep(15 * (attempt + 1))


def main():
    today = dt.datetime.now(dt.timezone(dt.timedelta(hours=3))).date()  # Eesti aeg (piisav täpsus)
    year = today.year if today.month >= 8 else today.year - 1
    viewer = call('ttviewer.getTTViewerData', [None, year])
    reg = viewer['regular']
    tts = [t for t in reg['timetables'] if not t.get('hidden')]

    def start(t):
        # Kool unustab vahel Edupage'is alguskuupäeva õigeks panna (nt "19.10-23.10" datefrom 2026-08-01),
        # seega usalda esmalt nime alguses olevat kuupäeva
        m = re.match(r'\s*(\d{1,2})\.\s*(\d{1,2})', t.get('text') or '')
        if m:
            d, mo = int(m.group(1)), int(m.group(2))
            try:
                return dt.date(year if mo >= 8 else year + 1, mo, d)
            except ValueError:
                pass
        return dt.date.fromisoformat(t['datefrom'])
    # uusim nädal, mis on juba alanud või algab 2 päeva jooksul (nädalavahetusel järgmine nädal)
    cands = [t for t in tts if start(t) <= today + dt.timedelta(days=2)]
    best = max(cands, key=start) if cands else None
    num = best['tt_num'] if best else reg.get('default_num')
    text = best['text'] if best else ''
    data = call('regulartt.regularttGetData', [None, num])
    classes = [t for t in data['dbiAccessorRes']['tables'] if t['id'] == 'classes'][0]['data_rows']
    try:
        tunnid(data, num, start(best).isoformat() if best else None)
    except Exception as e:  # tunnid.json on lisa: selle viga ei tohi tunniplaani kontrolli peatada
        print(f'::warning::tunnid.json jäi tegemata ({e})')
    out = {
        'num': num,
        'default_num': reg.get('default_num'),
        'text': text,
        'datefrom': start(best).isoformat() if best else None,
        'classes': {c['name']: c['id'] for c in classes},
    }
    old = None
    if os.path.exists(OUT):
        with open(OUT, encoding='utf-8') as f:
            old = json.load(f)
        old.pop('checked', None)
    if old == out:
        print('muutusi pole:', num, text)
        return
    out['checked'] = today.isoformat()
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print('uuendatud:', num, text, len(out['classes']), 'klassi')


if __name__ == '__main__':
    try:
        main()
    except Exception as e:  # Edupage maas: jäta vana tunniplaan alles, ära märgi tööd ebaõnnestunuks
        print(f'::warning::Tunniplaani ei õnnestunud kontrollida ({e}). Vana tunniplaan jääb alles.')
        sys.exit(0)
