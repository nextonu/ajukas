"""Saadab Ajuka uued soovitused Discordi.

Käivitab GitHub Actions (.github/workflows/teavita.yml): cron-job.org iga 2 minuti tagant, GitHubi enda ajastus varuks.
Vajab GitHubi salajasi väärtusi (Settings → Secrets and variables → Actions):
  DISCORD_WEBHOOK       – Discordi webhooki aadress
  AJUKAS_BOT_PASSWORD   – Firebase'i kasutaja teavitaja@kasutaja.ajukas.app parool
Teavitaja konto saab firestore.rules järgi ainult soovitusi lugeda ja märkida need teavitatuks.
"""
import datetime as dt
import json
import re
import os
import sys
import urllib.error
import urllib.request

API_KEY = 'AIzaSyD4tAFZAiOhCyqvJ9XYNTlRZurorvdLfVw'  # avalik veebivõti, sama mis lehel
PROJECT = 'ajukas-7be66'
BOT_EMAIL = 'teavitaja@kasutaja.ajukas.app'
DOCS = f'https://firestore.googleapis.com/v1/projects/{PROJECT}/databases/(default)/documents'
SITE = 'https://nextonu.github.io/ajukas/#soovitused'
MAX_MESSAGES = 5          # rohkem korraga ei saadeta (rämpsu korral tuleb üks kokkuvõte)
FRESH = dt.timedelta(hours=24)  # vanemaid soovitusi ei teavitata, ainult märgitakse teavitatuks (GitHubi ajastus võib tunde hilineda)


def req(url, data=None, method=None, token=None):
    h = {'Content-Type': 'application/json'}
    if token:
        h['Authorization'] = 'Bearer ' + token
    r = urllib.request.Request(url, data=json.dumps(data).encode() if data is not None else None, headers=h, method=method)
    with urllib.request.urlopen(r, timeout=30) as resp:
        body = resp.read()
        return json.loads(body) if body else {}


def discord(hook, payload):
    payload['allowed_mentions'] = {'parse': []}  # @everyone jms ei tööta
    r = urllib.request.Request(hook, data=json.dumps(payload).encode(), headers={'Content-Type': 'application/json', 'User-Agent': 'Ajukas-teavitaja'})
    urllib.request.urlopen(r, timeout=30).read()


def val(f, key, default=''):
    v = f.get(key)
    if not v:
        return default
    for k in ('stringValue', 'timestampValue', 'booleanValue', 'integerValue'):
        if k in v:
            return v[k]
    if 'arrayValue' in v:
        return v['arrayValue'].get('values', [])
    return default


def main():
    hook = os.environ.get('DISCORD_WEBHOOK', '').strip()
    pw = os.environ.get('AJUKAS_BOT_PASSWORD', '').strip()
    if not hook or not pw:
        print('DISCORD_WEBHOOK või AJUKAS_BOT_PASSWORD puudub, jätan vahele.')
        return
    token = req(f'https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key={API_KEY}',
                {'email': BOT_EMAIL, 'password': pw, 'returnSecureToken': True})['idToken']
    # ainult viimase FRESH aja soovitused: nii kulub Firestore'i lugemisi vähe ka siis, kui töö käib iga paari minuti järel
    since = (dt.datetime.now(dt.timezone.utc) - FRESH).strftime('%Y-%m-%dT%H:%M:%SZ')
    rows = req(f'{DOCS}:runQuery', {'structuredQuery': {
        'from': [{'collectionId': 'soovitused'}],
        'where': {'fieldFilter': {'field': {'fieldPath': 'aeg'}, 'op': 'GREATER_THAN_OR_EQUAL', 'value': {'timestampValue': since}}},
        'orderBy': [{'field': {'fieldPath': 'aeg'}, 'direction': 'DESCENDING'}],
        'limit': 30}}, token=token)
    new = []
    for row in rows:
        d = row.get('document')
        if not d:
            continue
        f = d.get('fields', {})
        if val(f, 'teavitatud', False) is True:
            continue
        new.append((d['name'], f))
    new.reverse()  # vanemad enne
    now = dt.datetime.now(dt.timezone.utc)
    fresh = []
    for name, f in new:
        t = val(f, 'aeg')
        try:
            when = dt.datetime.fromisoformat(t.replace('Z', '+00:00'))
        except Exception:
            when = now
        if now - when <= FRESH and not f.get('kustutatud', {}).get('timestampValue'):
            fresh.append((name, f, when))
    for name, f, when in fresh[:MAX_MESSAGES]:
        tekst = val(f, 'tekst')[:1800]
        nimi = val(f, 'nimi') or 'Anonüümne'
        failid = len(val(f, 'failid', []))
        embed = {'title': 'Ajukasse saabus uus soovitus', 'url': SITE, 'description': tekst, 'color': 0xEAB308,
                 'fields': [{'name': 'Saatja', 'value': nimi[:100], 'inline': True}],
                 'timestamp': when.isoformat()}
        if failid:
            embed['fields'].append({'name': 'Failid', 'value': f'{failid} (vaata lehelt)', 'inline': True})
        discord(hook, {'username': 'Ajukas', 'embeds': [embed]})
    if len(fresh) > MAX_MESSAGES:
        discord(hook, {'username': 'Ajukas', 'content': f'… ja veel {len(fresh) - MAX_MESSAGES} soovitust. Vaata kõiki: {SITE}'})
    for name, f in new:
        req(f'https://firestore.googleapis.com/v1/{name}?updateMask.fieldPaths=teavitatud',
            {'fields': {'teavitatud': {'booleanValue': True}}}, method='PATCH', token=token)
    print(f'teavitatud: {min(len(fresh), MAX_MESSAGES)}, märgitud: {len(new)}')
    foorum(hook, token, since)


FOORUM = 'https://nextonu.github.io/ajukas/#foorum'


def teatatud(tee, token):
    """Teatatud postituse sisu Discordi jaoks: teema pealkiri ja tekst (foorum on avalik, autorit siin ei näidata)."""
    if not re.fullmatch(r'foorum/[A-Za-z0-9]+(/vastused/[A-Za-z0-9]+)?', tee or ''):
        return '-'
    try:
        d = req(f'{DOCS}/{tee}', token=token).get('fields', {})
        osad = tee.split('/')
        if len(osad) > 2:
            p = req(f'{DOCS}/foorum/{osad[1]}', token=token).get('fields', {})
            return 'Vastus teemas „' + val(p, 'pealkiri')[:150] + '”:\n> ' + val(d, 'tekst')[:1200].replace('\n', '\n> ')
        return 'Teema „' + val(d, 'pealkiri')[:150] + '”:\n> ' + val(d, 'tekst')[:1200].replace('\n', '\n> ')
    except urllib.error.HTTPError as e:
        return 'Postitust ei leitud (' + str(e.code) + '), võib-olla juba kustutatud.'


def foorum(hook, token, since):
    """Foorumi uued küsimused ja teated Discordi (et rikkumised jõuaksid kohe lehe tegijani)."""
    for col, kind in (('foorum', 'post'), ('foorumiteated', 'teade')):
        try:
            rows = req(f'{DOCS}:runQuery', {'structuredQuery': {
                'from': [{'collectionId': col}],
                'where': {'fieldFilter': {'field': {'fieldPath': 'aeg'}, 'op': 'GREATER_THAN_OR_EQUAL', 'value': {'timestampValue': since}}},
                'orderBy': [{'field': {'fieldPath': 'aeg'}, 'direction': 'ASCENDING'}],
                'limit': 20}}, token=token)
        except urllib.error.HTTPError as e:
            print('foorum: lugemine ei õnnestunud', col, e.code)
            continue
        sent = 0
        for row in rows:
            d = row.get('document')
            if not d or val(d.get('fields', {}), 'teavitatud', False) is True:
                continue
            f = d['fields']
            if sent < MAX_MESSAGES:
                if kind == 'post':
                    autor = 'Anonüümne' if val(f, 'anon', False) is True else val(f, 'kasutaja')
                    embed = {'title': 'Foorumis uus teema: ' + val(f, 'pealkiri')[:200], 'url': FOORUM, 'description': val(f, 'tekst')[:1500],
                             'color': 0x6CB6FF, 'fields': [{'name': 'Teema', 'value': val(f, 'teema') or '-', 'inline': True}, {'name': 'Autor', 'value': autor or '-', 'inline': True}]}
                else:
                    embed = {'title': '⚑ Teade foorumis: ' + (val(f, 'pohjus')[:200] or '-'), 'url': FOORUM, 'color': 0xF48771,
                             'description': teatatud(val(f, 'tee'), token)[:1500],
                             'fields': [{'name': 'Kus', 'value': val(f, 'tee')[:200], 'inline': False}]}
                discord(hook, {'username': 'Ajukas', 'embeds': [embed]})
                sent += 1
            req(f'https://firestore.googleapis.com/v1/{d["name"]}?updateMask.fieldPaths=teavitatud',
                {'fields': {'teavitatud': {'booleanValue': True}}}, method='PATCH', token=token)
        print(f'foorum {col}: saadetud {sent}')


if __name__ == '__main__':
    try:
        main()
    except urllib.error.HTTPError as e:
        body = e.read()[:300]
        if e.code >= 500 or e.code == 429:
            # Firebase'i või Discordi ajutine tõrge: teavitamata asjad jäävad alles ja saadetakse järgmisel korral (~2 min)
            print(f'::warning::Ajutine HTTP viga {e.code}, proovin järgmisel käivitusel uuesti. {body}')
            sys.exit(0)
        print('HTTP viga', e.code, body)
        sys.exit(1)
    except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
        print(f'::warning::Ühendus ei õnnestunud ({e}), proovin järgmisel käivitusel uuesti.')
        sys.exit(0)
