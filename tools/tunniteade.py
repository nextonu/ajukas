"""Tunni teavitus: kui tund saab läbi, saadab telefonidesse teate järgmise tunni ja ruumiga.

Käivitab GitHub Actions (.github/workflows/teavita.yml) iga 2 minuti tagant. Enamasti lõpetab kohe:
saadab ainult siis, kui mõni tund on just lõppemas (1 min enne kuni 6 min pärast lõppu) ja sel päeval tuleb veel tund.
Tunnid ja ruumid on failis tunnid.json (teeb tools/tunniplaan.py Edupage'i avalikust tunniplaanist).
Asendusi ja ruumimuudatusi see ei tea.

Vajab GitHubi salajasi väärtusi:
  VAPID_PRIVATE_KEY     – Web Pushi privaatvõti (avalik pool on index.html-is, VAPID)
  AJUKAS_BOT_PASSWORD   – teavitaja konto parool (loeb tellimusi kogust tunniteated)
Tellimuses on ainult brauseri push-aadress, võtmed ja klass: ei nime, kontot ega rühma. Rühma järgi valib õige tunni telefon ise (sw.js).

Proov ilma saatmata:  python -X utf8 tools/tunniteade.py --aeg 2026-12-14T09:55
"""
import datetime as dt
import json
import os
import re
import subprocess
import sys
import urllib.error
from zoneinfo import ZoneInfo

from teavita import API_KEY, BOT_EMAIL, DOCS, req, val

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENNE = dt.timedelta(seconds=60)    # nii palju enne tunni lõppu võib teate juba saata
PARAST = dt.timedelta(minutes=6)   # hiljem enam ei saada (vahetund on 10 min)
LUBATUD = re.compile(r'https://(fcm\.googleapis\.com|updates\.push\.services\.mozilla\.com|web\.push\.apple\.com|[a-z0-9-]+\.notify\.windows\.com)/')
SUB = 'https://nextonu.github.io'  # ilma teeta: pywebpush ei võta muud kuju vastu


def jargmine(d, now):
    """Tagastab (lõppenud tunni nr, järgmise tunni algus, {klass: järgmised tunnid}) või None, kui praegu pole midagi saata."""
    if not d.get('datefrom'):
        return None
    paevi = (now.date() - dt.date.fromisoformat(d['datefrom'])).days
    if not 0 <= paevi < 7 or now.weekday() > 4:
        return None  # vaheaeg, nädalavahetus või vana nädala tunniplaan
    for i, (_, lopp) in enumerate(d['ajad'][:-1]):
        h, m = map(int, lopp.split(':'))
        end = now.replace(hour=h, minute=m, second=0, microsecond=0)
        if end - ENNE <= now < end + PARAST:
            p = i + 1
            out = {}
            for klass, k in d['klassid'].items():
                # ainult tunnid, mis algavad järgmisel tunnil ja millel on ruum (mitme tunni pikkune tund ei ole „järgmine”)
                nxt = [{'s': x['s'], 'g': x['g'], 'r': x['r']} for x in k['p'][now.weekday()] if x['p'] == p + 1 and x['r']]
                if nxt:
                    out[klass] = nxt
            return (p, d['ajad'][p][0], out) if out else None
    return None


def main():
    now = dt.datetime.now(ZoneInfo('Europe/Tallinn'))
    proov = '--aeg' in sys.argv
    priv = os.environ.get('VAPID_PRIVATE_KEY', '').strip()
    m = re.search(r'PRIVATE=(\S+)', priv)  # saladusse võib olla kleebitud terve võtmefail
    if m:
        priv = m.group(1)
    if not proov and not re.fullmatch(r'[A-Za-z0-9_-]{43}=?', priv):
        # nähtav ka Actionsi lehel: ilma võtmeta teateid ei tule
        print('::warning::VAPID_PRIVATE_KEY puudub või on vigane, tunni teavitusi ei saadeta')
    if proov:
        now = dt.datetime.fromisoformat(sys.argv[sys.argv.index('--aeg') + 1]).replace(tzinfo=ZoneInfo('Europe/Tallinn'))
    with open(os.path.join(ROOT, 'tunnid.json'), encoding='utf-8') as f:
        d = json.load(f)
    j = jargmine(d, now)
    if not j:
        print('praegu pole midagi saata')
        return
    p, alg, klassid = j
    payloads = {c: json.dumps({'t': 'tund', 'c': c, 'p': p + 1, 'alg': alg, 'k': k}, ensure_ascii=False, separators=(',', ':')) for c, k in klassid.items()}
    print('järgmine tund', p + 1, 'algab', alg, '· klasse', len(payloads), '· pikim teade', max(len(x.encode()) for x in payloads.values()), 'baiti')
    if proov:
        print(payloads.get(sys.argv[sys.argv.index('--klass') + 1] if '--klass' in sys.argv else '11-J'))
        return
    pw = os.environ.get('AJUKAS_BOT_PASSWORD', '').strip()
    if not priv or not pw:
        print('VAPID_PRIVATE_KEY või AJUKAS_BOT_PASSWORD puudub, jätan vahele.')
        return
    token = req(f'https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key={API_KEY}',
                {'email': BOT_EMAIL, 'password': pw, 'returnSecureToken': True})['idToken']
    # üks teade tunni kohta: märgi enne saatmist, et järgmine käivitus (2 min pärast) uuesti ei saadaks
    mark = now.strftime('%Y-%m-%d') + '#' + str(p)
    try:
        if val(req(f'{DOCS}/seaded/tunniteade', token=token).get('fields', {}), 'viimane') == mark:
            print('juba saadetud:', mark)
            return
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
    req(f'{DOCS}/seaded/tunniteade', {'fields': {'viimane': {'stringValue': mark}}}, method='PATCH', token=token)
    docs = req(f'{DOCS}/tunniteated?pageSize=300', token=token).get('documents', [])
    if not docs:
        print('tellijaid pole')
        return
    subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', 'pywebpush'], check=True)
    from pywebpush import WebPushException, webpush
    ok = kadunud = viga = 0
    for doc in docs:
        f = doc.get('fields', {})
        ep = val(f, 'ep')
        payload = payloads.get(val(f, 'klass') or '11-J')  # klassita tellimused on ajast, kui teavitus oli ainult 11-J jaoks
        if not payload or not LUBATUD.match(ep or ''):
            continue
        try:
            webpush(subscription_info={'endpoint': ep, 'keys': {'p256dh': val(f, 'p256dh'), 'auth': val(f, 'auth')}},
                    data=payload, vapid_private_key=priv, vapid_claims={'sub': SUB}, ttl=600, headers={'Urgency': 'high'}, timeout=15)
            ok += 1
        except WebPushException as e:
            code = e.response.status_code if e.response is not None else 0
            if code in (404, 410):  # tellimus on brauseris tühistatud: kustuta
                try:
                    req('https://firestore.googleapis.com/v1/' + doc['name'], method='DELETE', token=token)
                except urllib.error.HTTPError:
                    pass
                kadunud += 1
            else:
                viga += 1
                print('push ei õnnestunud:', code)
        except Exception as e:  # üks vigane tellimus ei tohi teisi peatada
            viga += 1
            print('push ei õnnestunud:', type(e).__name__)
    print(f'saadetud {ok}, kustutatud {kadunud}, vigu {viga}')


if __name__ == '__main__':
    try:
        main()
    except Exception as e:  # teavitus on lisa: viga ei tohi soovituste teavitust peatada
        print(f'::warning::Tunni teavitus ebaõnnestus ({type(e).__name__}: {e})')
        sys.exit(0)
