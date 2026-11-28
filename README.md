# git-pulse: Git Repo Visualizer & Bus Factor Analyzer

`git-pulse` analyzuje libovolný lokální Git repozitář a ukáže, **kdo kód skutečně vlastní**, **kde je riziko technického dluhu** a **kdy tým pracuje**. Výsledek vypíše barevně do terminálu a uloží jako samostatný interaktivní HTML report.

- **Rychlé:** jeden `git log --numstat` přes `subprocess`, žádný GitPython. Opakované běhy používají inkrementální cache.
- **Minimum závislostí:** `rich` a `jinja2`.
- **Python 3.11+**

## Rychlý start na Windows (dvojklik)

| Soubor | Co udělá |
|---|---|
| `git-pulse-launcher.bat` | Otevře malé okno: vybereš složku libovolného repozitáře (**Browse…** nebo vložíš cestu a dáš Enter) a report se otevře v prohlížeči. Pamatuje si poslední repozitáře (dvojklik v seznamu je znovu otevře) i nastavení exclude. Reporty ukládá do `%LOCALAPPDATA%\git-pulse\reports`. |
| `git-pulse-gui.bat` | Spustí webové GUI se všemi repozitáři ve složce vedle projektu (např. `Documents\repos`). Okno konzole nech otevřené, jeho zavřením se server vypne. Jiné složky: `git-pulse-gui.bat D:\work`. |

Při prvním spuštění si oba soubory samy vytvoří `.venv` a nainstalují závislosti. Potřebují jen Python 3.11+ v `PATH`. Zástupce na plochu vytvoříš pravým tlačítkem na `.bat` → *Odeslat* → *Plocha (vytvořit zástupce)*.

## Instalace

```bash
pip install -e .            # nebo: pip install -e ".[dev]" (včetně pytest)
```

Kromě `git-pulse` se nainstaluje i `git-pulse-launcher`, tedy desktopový launcher bez okna konzole.

## Webové GUI

```bash
git-pulse serve                          # prohledá aktuální složku a její nadřazenou
git-pulse serve ~/code ~/work --port 9000
```

Spustí lokální server na `http://127.0.0.1:8765` a otevře prohlížeč. V GUI:

- **seznam repozitářů** nalezených v zadaných složkách (do hloubky 2, bez `node_modules`, `vendor` apod.), seřazený podle poslední aktivity, s vyhledáváním, počtem commitů a příznakem `cached`,
- **otevření libovolné cesty** zadané ručně,
- **nastavení analýzy** (exclude, větev, half-life, základ vlastnictví), které si prohlížeč pamatuje,
- **report** stejný jako v HTML souboru, navíc s lištou „All repositories“ a tlačítkem „Re-analyze“.

Server používá jen standardní knihovnu (`http.server`), poslouchá pouze na `127.0.0.1` a odmítá požadavky s cizí hlavičkou `Host`, takže se k němu jiný web nedostane ani přes DNS rebinding. Když je port obsazený, vybere si volný. Zastavuje se `Ctrl+C`.

## Použití v terminálu

```bash
git-pulse ~/code/muj-projekt
python -m git_pulse ~/code/muj-projekt                       # totéž bez entry pointu

git-pulse . -e package-lock.json -e "*.min.js,vendor/"       # ignorovat soubory (glob, opakovatelné / čárkou)
git-pulse . --html out/report.html                           # vlastní cesta reportu (výchozí: git-pulse-report.html)
git-pulse . --no-html --json -                               # surové metriky jako JSON na stdout
git-pulse . --rev release/2.0 --top 25 --half-life 180
```

| Přepínač | Výchozí | Význam |
|---|---|---|
| `repo` | `.` | cesta k repozitáři (může být i podsložka) |
| `--rev` | `HEAD` | analyzovaná větev/revize |
| `-e, --exclude GLOB` | | ignorované cesty; shoda s celou cestou, názvem souboru i adresářem (`vendor/`) |
| `--html [PATH]` / `--no-html` | `git-pulse-report.html` | HTML report |
| `--json PATH` | | export metrik (`-` = stdout) |
| `--top N` | 15 | počet hotspotů |
| `--half-life DAYS` | 365 | poločas stárnutí vah vlastnictví |
| `--ownership lines\|commits` | `lines` | základ vlastnictví: vážené změněné řádky, nebo vážený počet commitů |
| `--silo-threshold` | 0.90 | podíl jednoho autora, od kterého je soubor „knowledge silo“ |
| `--no-merge-authors` | | vypne slučování aliasů autorů |
| `--no-cache` | | nečte ani nezapisuje `.git/git-pulse-cache.json` |
| `-q, --quiet` | | bez výstupu do terminálu |

## Co a jak se počítá

**Data.** `git log <rev> --no-merges --reverse --numstat -M` s oddělovači `0x1E`/`0x1F`. Merge commity se přeskakují, binární soubory (`-  -` v numstat) se ignorují a přejmenování (`a => b`, `src/{a => b}/x`) se sledují, takže historie souboru přežije přesun. Autoři respektují `.mailmap` a navíc se slučují zřejmé aliasy: stejný e-mail, stejné normalizované jméno, nebo jméno odpovídající loginu z GitHub noreply e-mailu (`Taylor Otwell` = `taylorotwell`).

**Přehled.** Počet commitů, autoři (aktivní = commit v posledních 180 dnech historie), stáří, churn (přidané a smazané řádky), soubory a řádky na HEAD.

**Vlastnictví souboru.** Pro každý soubor, který existuje na HEAD, má každý autor váhu

```
váha = Σ  2^(-(t_poslední_commit − t_commitu) / half_life) × max(1, přidané + smazané)
```

a vlastnictví je jeho podíl na součtu vah. Novější práce tedy váží víc. Počet řádků souboru je čistý součet `přidané − smazané` z historie, takže se nemusí číst pracovní strom.

**Bus Factor.** Každý autor „vlastní“ `Σ řádky_souboru × podíl_na_souboru`. Bus Factor je nejmenší počet autorů (seřazených podle vlastnictví), kteří dohromady vlastní **> 50 %** řádků. Hodnocení: 1 = kritické, 2 = vysoké riziko, 3–4 = střední, 5+ = zdravé.

**Knowledge Silos.** Soubory, které jeden autor vlastní z **> 90 %**, s příznakem, jestli je vlastník ještě aktivní. Neaktivní vlastník znamená nejvyšší riziko.

**Hotspots.** `skóre = počet_commitů × ln(1 + churn)`, top 15 existujících souborů.

**Časová analýza.** Matice 7×24 (Po–Ne × 0–23 h) v **lokálním čase autora** (podle jeho časové zóny v commitu). Report uvádí nejproduktivnější hodinu, nejrušnější den, noční kód (22:00–05:59) a víkendový kód.

## Výstupy

**Terminál** (`rich`): přehled, panel Bus Factoru s varováním, tabulka vlastnictví, Top hotspots, Knowledge silos a sloupcový graf aktivity po dnech s hodinovým sparkline.

**HTML** (jeden soubor, tmavé UI, Tailwind CDN + Chart.js CDN, data vložená jako JSON):
- KPI karty a polokruhový ukazatel Bus Factoru,
- koláčový graf vlastnictví a sloupcový graf commitů podle autorů (barva patří autorovi napříč grafy),
- interaktivní heatmapa 7×24 s tooltipy a filtrem podle autora, statistiky se přepočítají,
- graf commitů po měsících,
- vyhledávatelné a řaditelné tabulky Hotspots, Knowledge Silos (filtr „vlastník neaktivní“) a Autorů.

Report potřebuje pro načtení CDN připojení k internetu. Samotná data jsou v souboru.

## Výkon

První běh trvá přibližně tolik, kolik trvá samotný `git log --numstat`. Výpočet diffů v gitu je nejdražší část, parsování v Pythonu trvá jen desítky ms. Výsledek se uloží do `.git/git-pulse-cache.json` (mimo pracovní strom) a další běhy načtou z gitu jen nové commity (`starý_tip..nový_tip`). Když se historie přepíše (rebase/reset), cache se sama přestaví. Změna `--exclude` cache neinvaliduje, filtry se aplikují až po načtení.

Měřeno na klonu `laravel/laravel` (5 591 non-merge commitů, 15 let historie):

| | čas |
|---|---|
| první běh (git log ≈ 2,3 s) | ~2,9 s |
| opakovaný běh (cache hit) | **~0,3 s** analýza, ~0,7 s včetně startu Pythonu |

## Testy

```bash
pytest -q
```

`tests/fixture_repo.py` vytvoří deterministický repozitář se 4 autory (časové zóny, víkendová a noční práce, přejmenování, binární soubor, lockfile, smazaný soubor, merge commit). Testy kontrolují všechny metriky proti hodnotám spočítaným ručně. Ukázkový repozitář si můžete vytvořit i sami:

```bash
python tests/fixture_repo.py demo-repo
git-pulse demo-repo -e package-lock.json
```

## Struktura

```
git_pulse/
  gitlog.py          # subprocess + parser git log --numstat, Excluder
  cache.py           # inkrementální cache v .git/
  identity.py        # slučování aliasů autorů
  analysis.py        # všechny metriky (čisté funkce)
  render_terminal.py # rich výstup
  render_html.py     # jinja2 → single-file HTML
  pipeline.py        # repo → report (sdílí CLI i GUI)
  server.py          # git-pulse serve (webové GUI)
  launcher.py        # desktopový launcher (Tkinter)
  templates/         # report, GUI a chybová stránka
  cli.py, __main__.py
tests/
```
