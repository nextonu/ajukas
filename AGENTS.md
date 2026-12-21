# Ajukas: juhend Codexile (ja igale teisele AI-agendile)

**Kõik reeglid on failis [`CLAUDE.md`](CLAUDE.md). Loe see enne iga tööd läbi ja täida seda nii, nagu see oleks kirjutatud sulle.** Kus seal on kirjas „Claude”, mõeldakse ka sind. Selles failis on ainult see, mis puudutab kahe agendi koostööd.

## Vestluse alguses

1. Loe `CLAUDE.md`.
2. Kui kaust `D:\GIT\nextcode\.claude\memory\` on olemas, loe sealt `MEMORY.md`, `ajukas-study-site.md` ja `handoff.md` (UTF-8). Seal on kasutaja eelistused ja pooleli tööd. Need failid on ainult kasutaja arvutis: ära kopeeri nende sisu siia avalikku repo'sse.

## Koostöö Claude Code'iga

- **Ainult üks agent muudab korraga.** Peaaegu kogu leht on üks fail, `index.html`. Enne muutmist käivita `git status` ja `git pull --rebase`. Kui seal on võõraid muudatusi, mida sa ei teinud, ära neid tagasi võta ega üle kirjuta: küsi kasutajalt.
- Kui kasutaja palub **üle vaadata** („vaata viimane commit üle”), siis ära muuda faile. Anna nimekiri: vead, valed faktid ja reeglirikkumised (`CLAUDE.md` järgi), igaühe juures koht failis. Parandab see, kellele kasutaja selle annab.
- Kui jätad töö pooleli, kirjuta kirje faili `D:\GIT\nextcode\.claude\memory\handoff.md`: mis on tehtud, mis on järgmine samm, mis jäi kontrollimata.
- Commit'i lõppu pane oma nimi, näiteks `Co-Authored-By: Codex <noreply@openai.com>`, mitte Claude'i oma.

## Mida kindlasti mitte

- Ära ava kausta `.secrets/` ega prindi võtmeid. Ära pane lehele hindeid, isikuandmeid ega õpetajate faile (vt `CLAUDE.md`, „Turvalisus”).
- Ära ava sisselogimise aknaid ega kasuta kooli kontosid ilma kasutaja loata.
- Kui sul ei ole mõnda tööriista, millest `CLAUDE.md` räägib (näiteks Playwright, Chrome), ütle seda kasutajale. Ära jäta kontrolli vaikselt vahele.
