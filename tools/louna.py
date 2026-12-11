"""Loeb PERG-i koolilõuna nädalamenüü ja kirjutab selle faili louna.json.

Menüü on kooli lehel https://perg.ee/toitlustus/ PDF-failina (tavaliselt kaks nädalat ühes failis).
Leht ise ei saa perg.ee-st faili küsida (teise lehe päringud on keelatud) ega PDF-i lugeda,
seega teeb seda GitHub Actions paar korda päevas (.github/workflows/louna.yml).

Käsitsi:  pip install pypdf
          python -X utf8 tools/louna.py            (võtab kooli lehelt)
          python -X utf8 tools/louna.py fail.pdf   (loeb antud faili, võrku ei kasuta)
"""
import datetime as dt
import io
import json
import os
import re
import sys
import urllib.parse
import urllib.request

LEHT = 'https://perg.ee/toitlustus/'
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'louna.json')
UA = {'User-Agent': 'Mozilla/5.0 (Ajukas lõunamenüü)'}
PAEVAD = ['esmaspäev', 'teisipäev', 'kolmapäev', 'neljapäev', 'reede']
# read, mis ei ole toidud
MUU = re.compile(r'^(Kcal|Valgud|Rasvad|Süsivesikud|Allergeen|Kogus|Pelgulinna|Kool$|Koolisöökla|Joogivesi|Täpsemat|\d+\s*[–-]\s*\d+\s*klass|10 päeva keskmine)', re.I)
# iga päev samad lisad: lehel näidatakse neid üks kord menüü all
IGAPAEV = re.compile(r'^(Kastmevalik salatitele|Seemnesegu|Maitsevesi|Piim\b|Leivatoodete valik)', re.I)


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
        return r.read()


def pdf_tekst(data):
    from pypdf import PdfReader
    return [pg.extract_text() or '' for pg in PdfReader(io.BytesIO(data)).pages]


def nimi(rida):
    """Toidu nimi ilma lõpus olevate arvudeta (kogus, kcal, allergeenid). Tühi, kui real on ainult arvud."""
    x = re.sub(r'(\s+[\d.,;]+)+\s*$', '', rida).strip()
    return '' if re.fullmatch(r'[\d.,;\s]*', x) else x


def loe_leht(tekst):
    """Üks PDF-i leht = üks nädal. Tagastab None, kui lehel pole nädalamenüüd."""
    m = re.search(r'(\d{1,2})\.(\d{1,2})\.(\d{4})\s*-\s*(\d{1,2})\.(\d{1,2})\.(\d{4})', tekst)
    if not m:
        return None
    algus = dt.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    lopp = dt.date(int(m.group(6)), int(m.group(5)), int(m.group(4)))
    algus -= dt.timedelta(days=algus.weekday())   # esmaspäev
    nadal = {'algus': algus.isoformat(), 'lopp': lopp.isoformat(), 'paevad': []}
    t = re.search(r'Teemanädal:\s*(.+)', tekst)
    if t:
        nadal['teema'] = t.group(1).strip()
    paev, osa = None, 'toidud'
    for rida in tekst.split('\n'):
        rida = rida.strip()
        if not rida:
            continue
        p = re.match(r'(%s)\b' % '|'.join(PAEVAD), rida, re.I)
        if p:
            i = PAEVAD.index(p.group(1).lower())
            paev = {'kp': (algus + dt.timedelta(days=i)).isoformat(), 'toidud': [], 'taimne': []}
            nadal['paevad'].append(paev)
            osa = 'toidud'
            continue
        if paev is None:
            continue
        if re.match(r'Nädala keskmine', rida, re.I):
            paev = None
            continue
        if re.match(r'Kokku', rida, re.I):
            osa = 'taimne'   # pärast kokkuvõtet tuleb taimne valik
            continue
        n = nimi(rida)
        if not n or MUU.match(n):
            continue
        if IGAPAEV.match(n):
            continue
        paev[osa].append(n)
    nadal['paevad'] = [p for p in nadal['paevad'] if p['toidud']]
    return nadal if nadal['paevad'] else None


def main():
    if len(sys.argv) > 1:
        failid = [(sys.argv[1], open(sys.argv[1], 'rb').read())]
    else:
        html = get(LEHT).decode('utf-8', 'replace')
        lingid = []
        for h in re.findall(r'href="([^"]+\.pdf)"', html, re.I):
            u = urllib.parse.urljoin(LEHT, h)
            if urllib.parse.urlparse(u).netloc.endswith('perg.ee') and re.search(r'men', u, re.I) and u not in lingid:
                lingid.append(u)
        if not lingid:
            sys.exit('Kooli lehelt ei leitud ühtegi menüü PDF-i. louna.json jääb samaks.')
        failid = [(u, get(u)) for u in lingid]

    nadalad = {}
    for allikas, data in failid:
        for tekst in pdf_tekst(data):
            n = loe_leht(tekst)
            if n:
                n['allikas'] = allikas if allikas.startswith('http') else LEHT
                nadalad[n['algus']] = n
    if not nadalad:
        sys.exit('PDF-ist ei saanud ühtegi nädalat kätte. louna.json jääb samaks.')

    # vanad nädalad jäävad alles, kuni need on käimas (uues failis ei pruugi jooksvat nädalat enam olla)
    try:
        vana = json.load(open(OUT, encoding='utf-8'))
    except (OSError, ValueError):
        vana = {}
    piir = (dt.date.today() - dt.timedelta(days=7)).isoformat()
    for n in vana.get('nadalad', []):
        if n['algus'] not in nadalad and n['lopp'] >= piir:
            nadalad[n['algus']] = n
    uus = {'leht': LEHT, 'nadalad': [nadalad[k] for k in sorted(nadalad)]}
    if uus == {k: vana.get(k) for k in ('leht', 'nadalad')}:
        print('Muutusi ei ole.')
        return
    uus['uuendatud'] = dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    with open(OUT, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(uus, f, ensure_ascii=False, indent=1)
        f.write('\n')
    print('Kirjutasin louna.json: nädalad', ', '.join(n['algus'] for n in uus['nadalad']))


if __name__ == '__main__':
    main()
