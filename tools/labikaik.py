"""Käib brauseris läbi kõik lehed ja vahekaardid (ka „Testi ennast” valikud) ja otsib vigu.

Kasutus:  python -X utf8 tools/labikaik.py                    (telefon 390 px ja arvuti 1300 px)
          python -X utf8 tools/labikaik.py 360                (ainult see laius)
          python -X utf8 tools/labikaik.py --paev 2027-02-01  (nagu oleks see kuupäev: mis kuupäevakastid on näha)

Vaja:  pip install playwright  (kasutab arvutis olevat Chrome'i; heli on vaigistatud)
Leiab: JS-vead, külgsuunas ülevoolu (miski on ekraanist laiem), katkised lehesisesed lingid, topelt-id-d.
Lõpetab koodiga 1, kui midagi leidis. Ülesehitust (vahekaartide järjekord, Viited jne) kontrollib tools/kontroll.py.
"""
import asyncio, pathlib, sys

from playwright.async_api import async_playwright

URL = (pathlib.Path(__file__).resolve().parent.parent / 'index.html').as_uri()
ARGS = ['--mute-audio', '--allow-file-access-from-files']

JS_YLEVOOL = """() => {
  const de = document.documentElement, W = window.innerWidth, out = [];
  if (de.scrollWidth > W + 1) {
    const v = document.querySelector('.view:not([hidden])');
    for (const el of (v ? v.querySelectorAll('*') : [])) {
      const r = el.getBoundingClientRect();
      if (!r.width || r.right <= W + 2 || out.length >= 4) continue;
      let p = el.parentElement, clip = false;
      while (p && p !== document.body) { if (/(auto|scroll|hidden)/.test(getComputedStyle(p).overflowX)) { clip = true; break; } p = p.parentElement; }
      if (!clip) out.push(el.tagName + '.' + String(el.className && el.className.baseVal !== undefined ? el.className.baseVal : el.className).slice(0, 40) + ' «' + (el.textContent || '').trim().slice(0, 40) + '»');
    }
  }
  return out;
}"""

JS_ALGUS = """() => {
  const ids = {}, dup = [], bad = [];
  document.querySelectorAll('[id]').forEach(e => { if (ids[e.id]) dup.push(e.id); ids[e.id] = 1; });
  document.querySelectorAll('a[href^="#"]').forEach(a => {
    const h = a.getAttribute('href').slice(1);
    if (h && h !== 'soovita' && !document.getElementById(h) && !document.getElementById('v-' + h)) bad.push('#' + h + ' «' + a.textContent.trim().slice(0, 30) + '»');
  });
  const views = [...document.querySelectorAll('.view')].map(v => ({ id: v.id.slice(2), tabs: [...v.querySelectorAll('[role=tab]')].map(t => t.getAttribute('aria-controls')) }));
  return { dup, bad, views };
}"""

JS_AEG = """() => ({
  millal: [...document.querySelectorAll('.key.millal')].map(b => b.closest('.view').id.slice(2) + ': ' + b.textContent.replace(/\\s+/g, ' ').slice(6, 90)),
  ained: [...document.querySelectorAll('.subjtood')].map(b => b.closest('.view').id.slice(2) + ' (' + b.querySelectorAll('li').length + ')'),
  peidus: [...document.querySelectorAll('[data-tood], [data-kuni]')].filter(e => e.hidden).map(e => (e.getAttribute('data-tood') || e.getAttribute('data-kuni'))),
  jargmine: [...document.querySelectorAll('.kp-jargmine')].map(e => e.getAttribute('data-kp')),
})"""


async def labi(p, laius, paev):
    vead = []
    try:
        b = await p.chromium.launch(channel='chrome', headless=True, args=ARGS)
    except Exception:
        b = await p.chromium.launch(headless=True, args=ARGS)
    pg = await b.new_page(viewport={'width': laius, 'height': 900})
    if paev:
        await pg.clock.set_fixed_time(paev + 'T10:00:00')
    kus = ['algus']
    pg.on('pageerror', lambda e: vead.append('JS-viga  %s: %s' % (kus[0], str(e)[:200])))
    pg.on('console', lambda m: vead.append('konsool  %s: %s' % (kus[0], m.text[:200]))
          if m.type == 'error' and 'ERR_' not in m.text and 'Failed to load resource' not in m.text else None)
    await pg.add_init_script("localStorage.setItem('ajukas-klass', '11-J')")  # tööde kastid on ainult 11-J klassil
    await pg.goto(URL)
    await pg.wait_for_timeout(1500)
    info = await pg.evaluate(JS_ALGUS)
    vead += ['topelt id  ' + x for x in info['dup']] + ['katkine link  ' + x for x in info['bad']]
    olekuid = 0

    async def vaata():
        nonlocal olekuid
        olekuid += 1
        for x in await pg.evaluate(JS_YLEVOOL):
            vead.append('ülevool  %s: %s' % (kus[0], x))

    for v in info['views']:
        kus[0] = v['id']
        await pg.evaluate("h => { location.hash = h === 'home' ? '' : h; }", v['id'])
        await pg.wait_for_timeout(250)
        for tab in v['tabs'] or [None]:
            kus[0] = v['id'] + ('/' + tab if tab else '')
            if tab:
                await pg.evaluate("t => { const b = document.getElementById('t-' + t); if (b) b.click(); }", tab)
                await pg.wait_for_timeout(120)
            await pg.evaluate("() => { const v = document.querySelector('.view:not([hidden])'); if (v) v.querySelectorAll('section:not([hidden]) details, :scope > details, .lisainfo').forEach(d => { d.open = true; }); }")
            await vaata()
            n = await pg.evaluate("t => { const s = t && document.getElementById(t); return s ? s.querySelectorAll('.tmode-btn').length : 0; }", tab)
            for i in range(n):   # Testi ennast: iga valik eraldi
                kus[0] = '%s/%s valik %d' % (v['id'], tab, i + 1)
                await pg.evaluate("([t, i]) => { const s = document.getElementById(t); const b = s.querySelectorAll('.tmode-btn')[i]; if (b) b.click(); s.querySelectorAll('details').forEach(d => { d.open = true; }); }", [tab, i])
                await pg.wait_for_timeout(120)
                await vaata()
    aeg = await pg.evaluate(JS_AEG) if paev else None
    await b.close()
    return olekuid, vead, aeg


async def main():
    arg = sys.argv[1:]
    paev = None
    if '--paev' in arg:
        i = arg.index('--paev'); paev = arg[i + 1]; del arg[i:i + 2]
    laiused = [int(x) for x in arg] or [390, 1300]
    halb = 0
    async with async_playwright() as p:
        for w in laiused:
            n, vead, aeg = await labi(p, w, paev)
            print('%d px: %d vaadet, vigu %d' % (w, n, len(vead)))
            for x in vead[:40]:
                print('   ' + x)
            halb += len(vead)
            if aeg:
                print('   kuupäev %s' % paev)
                print('   „Millal” kastid:', '; '.join(aeg['millal']) or 'pole')
                print('   aine lehe „Järgmised tööd”:', ', '.join(aeg['ained']) or 'pole')
                print('   peidetud (data-tood, data-kuni):', ', '.join(aeg['peidus']) or 'pole')
                print('   ajakavas järgmine:', ', '.join(aeg['jargmine']) or 'pole')
    sys.exit(1 if halb else 0)


asyncio.run(main())
