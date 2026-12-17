# Ajukas: juhend Claude'ile

Ajukas on klassi õppeleht (GitHub Pages, https://nextonu.github.io/ajukas/). Kogu leht on üks fail: `index.html` (HTML, CSS, JS ja küsimuste andmed `<script type="application/json" id="quiz-data">`).

**Vasta alati eesti keeles ja lihtsate sõnadega.** Lehe tekst on 17-aastastele: kui õpetaja slaidil on raske sõna, kirjuta põhitekstis lihtne tähendus ja slaidi sõna sulgudesse.

## Iga muudatuse järel

1. `python -X utf8 tools/teade.py sees` (näitab lehel „Lehte uuendatakse praegu”), lisa `teade.json` commit'i.
2. `git pull --rebase` enne push'i: bot teeb main'i ka ise commit'e. **Leht uueneb ainult `main` harust.** Kui töötad pilves eraldi harus, ütle kasutajale selgelt, et muudatus jõuab lehele alles pärast PR-i ühendamist (merge) main'i, või küsi, kas võib otse main'i panna.
3. Commit'i sõnum eesti keeles, lõpus `Co-Authored-By: Claude <noreply@anthropic.com>`.
4. Kui kasutaja ütleb, et on valmis: `python tools/teade.py valjas`.
5. Kontrolli, et leht töötab: JS-vigu ei ole, vahekaardid avanevad, telefonis (≈360 px) ei keri tabel külgsuunas. Selleks on kaks tööriista:
   - `python -X utf8 tools/kontroll.py`: ülesehitus ilma brauserita (topelt-id-d, katkised lehesisesed lingid, vahekaartide järjekord, „Viited”, TOOD).
   - `python -X utf8 tools/labikaik.py`: käib Chrome'is läbi kõik vahekaardid telefoni ja arvuti laiusel (vajab Playwrighti). `--paev AAAA-KK-PP` näitab, mis kuupäevakastid sel päeval näha on.

## Turvalisus (avalik repo!)

- Discordi webhook ja boti parool on ainult GitHubi saladustes (`DISCORD_WEBHOOK`, `AJUKAS_BOT_PASSWORD`). Ära kunagi pane neid faili ega küsi neid.
- eKooli parooli ei küsi ega salvesta kunagi.
- Õpetajate slaide, töölehtede ja töövihiku fotosid **ei laadi üles**. Neist kirjutatakse oma sõnadega ja viidatakse nime järgi vahekaardil „Viited”.
- Lehel ei tohi olla hindeid, isikuandmeid ega klassikaaslaste fotosid.
- Pildid ja helid ainult avalikust omandist (nt NASA, Wikimedia Commons PD). Pildid kausta `pildid/<aine>/`.

## Teemalehe reeglid

- Teema = `<div class="view" id="v-<teema>" data-parent="<aine>" ...>`, vahekaardid on `section role="tabpanel"`.
- **Kõik, mida õpilane ise teeb** (küsimused, proovitöö, ülesanded, mängud, treenerid) on vahekaardi **„Testi ennast”** all `.tmode` režiimidena. **Mitte kunagi eraldi vahekaardina.**
- Vahekaart **„Viited”** on alati viimane ja selle nimi on täpselt „Viited” (ka pealkiri `h2`): õpetaja materjalid nimega, kasutatud lingid ja `#soovita` kast („Midagi puudu?”).
- Vahekaartide järjekord lõpus: … | Testi ennast | Spikker | Viited. Paneelid (`section`) on failis samas järjekorras nagu vahekaardid.
- Paneeli ja vahekaardi id-sid **ei nimetata ümber** (nähtud-märgid ja märkmed on nende küljes). Id peab olema kogu lehe peale üks: enne uue panemist otsi, kas see on juba olemas (nt `ej-` on portfoolio, eesti jazz kasutab `ejazz-`).
- Ülesanded: `article.exq` (`.task` + `details` lahendusega). Küsimused: quiz-data võti, kirje `[teema, küsimus, vastus]` või `[..., 'lisa']`.
- Lehesisesed lingid vahekaardile: `href="#<paneeli-id>"`.
- `data-updated` muuda ainult **uue sisu** korral (uus teema või suur uus osa), mitte paranduste puhul. Avalehe ainekaardi märk „uus” tuleb **ainult uuest teemast** (`data-added`), mitte vana teema täiendamisest (kasutaja 17.12.2026).
- „Uuendused” nimekirja (avalehel) lisa ainult tähtsad muudatused.
- Klass `.end` on juba kasutusel (sõnalõpu esiletõst). Ära kasuta seda nime muuks.

## Tööde kuupäevad (TOOD)

- Massiiv `var TOOD = [...]` index.html-is: `{"d": "AAAA-KK-PP", "aine", "mis", "note", "link", "topic"}`.
- Ainult klassi ühised kontrolltööd ja hindelised tööd. **Mitte** igapäevased kodutööd (Opiq jms).
- Töid näeb **ainult siis, kui valitud klass on 11-J** (kasutaja 17.12.2026). Teiste klasside ja valimata klassi korral on kõik tööde kohad peidus.
- Rühm J19/J20 (= Mentorgrupp 19/20): nimekiri on **J20 järgi**. J19 ei näe aineid „Inglise keel” ja „Vene keel”, välja arvatud siis, kui töö on mõlemal rühmal koos: pane kirjele `"koos": true`.
- Enne kuupäeva lisamist kontrolli tunniplaani: `python -X utf8 tools/tunnid.py 11-J` (nädalad) ja `python -X utf8 tools/tunnid.py 11-J <nr>`. Kui sel päeval selle aine tundi pole, pane järgmine tund ja kirjuta `note`-i põhjus.
- **Tunniplaan muutub nädaliti.** Vaata alati SELLE nädala tunniplaani, mitte eelmise nädala oma. Kui seda nädalat pole veel avaldatud, ütle kasutajale, et kuupäev on oletus. (7.12.2026 oli Fausti kuupäev vale: panin T 8.12 eelmise nädala järgi, aga sel nädalal teisipäeval kirjandust polnud.)
- Pärast TOODi muutmist käivita `python -X utf8 tools/toodkontroll.py`. See kontrollib kõiki tulevasi töid avaldatud tunniplaanide järgi (VALE = sel päeval pole seda tundi). GitHub käivitab selle ka ise iga `index.html` muudatuse järel ja siis, kui ilmub uue nädala tunniplaan. Vea korral saadab see teate Discordi.
- TOODi kirjes `"kodus": true` = töö ei toimu tunnis (tähtaeg, Teamsi esitamine), seda ei kontrollita. `"tund": "eesti keel"` = töö on teise aine tunnis.
- Kui õpetaja hindamisjuhendis on midagi, mida peab ära andma (konspekt, Moodle'i testid jne), pane see aine lehe `.hind` hoiatuskasti.

### Kuupäev ei käi teema teksti sisse

Teema peab olema loetav ka aasta pärast. **Ära kirjuta teksti „töö on K 11.12”, „järgmisel nädalal”, „slaide veel pole” ega muud, mis ajaga valeks läheb.** Tulev kuupäev tuleb ainult TOODist ja kaob ise, kui päev on möödas (JS-i funktsioon `aeg`, käivitub koos `render()`-iga):

- TOODi kirje, millel on `topic` → teema esimesele vahekaardile tekib ise kast **„Millal”** (`.key.millal`) ja pealkirja juurde märk. Aine lehele tekib nimekiri „Järgmised tööd” (`.subjtood`).
- `"info"`: pikem tekst kasti „Millal” jaoks (kui puudub, võetakse `note`). `"week": true`: töö on terve nädala jooksul (`d` on esmaspäev).
- `"id": "x"` + `<li data-tood="x">… <span class="kp"></span></li>`: tekst on näha ainult seni, kuni töö `x` on ees; `.kp` sisse kirjutatakse kuupäev.
- `data-kuni="AAAA-KK-PP"`: element kaob pärast seda päeva (nt ühekordne teade).
- `data-kp="AAAA-KK-PP"` ajakava real (`ol.timeline li`): möödunud read tuhmuvad, järgmine saab märke „järgmine”.

Möödunud asjad võivad jääda, kui juures on aasta: tundide tabel „Tund (2026)”, allika viide „eKool, 9.10.2026”. Ainekaardi kirjelduses (`.stopic`) kuupäevi ei ole.

## Mida kasutaja EI taha (ära lisa tagasi)

Ainete lühendid, konto statistika, „Viita” nupp, kordamisplaan, mälukaardid (spaced repetition), YMusicu nupud, youtube-nocookie, suurendusklaasiga kursor, × sulgemisnupp joonistel, hall lahenduse tekst.

## Stiil

- Tume teema nagu VS Code. Tähtsad sõnad on lihtsalt paksus kirjas (`<b>`): ilma kollase kastita (kasutaja 11.12.2026) ja mitte värvilise tekstiga.
- Matemaatikas: valemid heledad (`.mx`), jagamine murruna (`.frac`), tulemused eraldi ridadel, selgita „miks”.
- Keemias: klassikaline struktuurivalem täisnurkadega; „graafiline valem” = joonvalem. Arvutis on joonised teksti kõrval, telefonis all.
- Visuaalsed suured muudatused näita enne kasutajale; väikesed nihked võib kohe üles panna.

## Koolilõuna

Nupp „Lõuna” avalehel näitab faili `louna.json`. Selle teeb `tools/louna.py` kooli lehe https://perg.ee/toitlustus/ menüü-PDF-ist (vajab `pypdf`); GitHub käivitab seda kolm korda päevas (`.github/workflows/louna.yml`). Käsitsi faili ei muudeta.
