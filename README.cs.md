# git-pulse: Git Repo Visualizer & Bus Factor Analyzer

[English](README.md) · **Čeština**

`git-pulse` analyzuje libovolný lokální Git repozitář a ukáže, **kdo kód skutečně vlastní**, **kde je riziko technického dluhu** a **kdy tým pracuje**. Výsledek vypíše barevně do terminálu a uloží jako samostatný interaktivní HTML report.

- **Rychlé:** jeden `git log --numstat` přes `subprocess`, žádný GitPython. Opakované běhy používají inkrementální cache.
- **Minimum závislostí:** `rich` a `jinja2`.
- **Python 3.11+**

## Tutoriál: jak to spustit

### Nejrychlejší cesta: jeden soubor `git-pulse.exe`

`git-pulse.exe` je celý nástroj v jednom souboru (asi 15 MB). Python k němu nepotřebuješ, jen **Git** ([git-scm.com](https://git-scm.com/downloads)).

1. Na GitHubu otevři **[Releases](https://github.com/tomandesMSH/git-pulse/releases/latest)**, stáhni `git-pulse-<verze>-windows-x64.zip` a rozbal ho kamkoli, třeba na plochu.
2. **Dvojklik na `git-pulse.exe`** otevře okno spouštěče (popsané níže v bodě A): vybereš repozitář a report se otevře v prohlížeči.
3. Z terminálu funguje jako běžný příkaz:

```powershell
.\git-pulse.exe C:\cesta\k\repozitari     # souhrn v terminálu + git-pulse-report.html
.\git-pulse.exe serve C:\Users\ja\repos   # webové GUI nad složkou s repozitáři
.\git-pulse.exe launcher                  # okno spouštěče
.\git-pulse.exe --help
```

Aby šel `git-pulse` spustit z libovolného terminálu, dej `git-pulse.exe` do složky, která je v `PATH`.

Spuštění trvá asi sekundu, protože se exe při každém startu rozbaluje do dočasné složky. Windows SmartScreen může u nepodepsaného exe ukázat varování *Systém Windows ochránil váš počítač*. Klikni na *Další informace* → *Přesto spustit*.

Exe si můžeš sestavit i sám ze zdrojového kódu: dvojklik na **`build-exe.bat`** ve složce projektu vytvoří v `dist\` exe, zip i wheel. Potřebuje k tomu Python.

V Releases je i wheel pro Python: `pip install git_pulse-<verze>-py3-none-any.whl` nainstaluje příkazy `git-pulse` a `git-pulse-launcher`.

Jestli nechceš exe, pokračuj kroky níže.

### 1. Co potřebuješ

- **Python 3.11 nebo novější.** Stáhneš ho z [python.org](https://www.python.org/downloads/). Při instalaci na Windows zaškrtni **„Add python.exe to PATH“**.
- **Git.** Stáhneš ho z [git-scm.com](https://git-scm.com/downloads).

Jestli obojí máš, ověříš v terminálu (PowerShell nebo cmd):

```powershell
python --version     # musí ukázat 3.11 nebo vyšší
git --version
```

### 2. Stáhni projekt

```powershell
cd $HOME\Documents\repos
git clone https://github.com/tomandesMSH/git-pulse.git
```

Nebo si stáhni ZIP z GitHubu (*Code* → *Download ZIP*) a rozbal ho.

### 3. Spusť to

Vyber si jeden ze tří způsobů. Nic dalšího instalovat nemusíš: při prvním spuštění si `.bat` soubory samy vytvoří prostředí `.venv` a nainstalují závislosti. Trvá to asi půl minuty, další spuštění jsou okamžitá.

#### A) Okno pro jeden repozitář (nejjednodušší)

1. Ve složce projektu dvakrát klikni na **`git-pulse-launcher.bat`**.
2. Otevře se okno *git-pulse*. Klikni na **Browse…** a vyber složku repozitáře, který chceš analyzovat. Můžeš také vložit cestu do pole *Repository folder* a zmáčknout **Enter**.
3. Počkej pár sekund. Report se sám otevře v prohlížeči.

Spouštěč si pamatuje poslední repozitáře: příště stačí dvojklik v seznamu *Recent*. Do pole *Exclude* napiš soubory, které se nemají počítat (např. `package-lock.json, *.min.js`). Tlačítko **Reports folder** otevře složku s uloženými reporty (`%LOCALAPPDATA%\git-pulse\reports`).

#### B) Webové GUI se všemi tvými repozitáři

1. Dvakrát klikni na **`git-pulse-gui.bat`**.
2. Otevře se okno konzole a prohlížeč se seznamem všech repozitářů ve složce, kde je projekt uložený (např. `Documents\repos`).
3. Klikni na repozitář a zobrazí se jeho report. Odkazem **← All repositories** se vrátíš zpět.
4. Až skončíš, zavři okno konzole. Tím se server vypne.

Chceš prohledat jinou složku? Spusť ho z terminálu s cestou: `git-pulse-gui.bat D:\work`.

#### C) Terminál

```powershell
cd $HOME\Documents\repos\git-pulse
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .

.\.venv\Scripts\git-pulse.exe C:\cesta\k\repozitari          # souhrn v terminálu + git-pulse-report.html
.\.venv\Scripts\git-pulse.exe serve                           # webové GUI
```

Pokud si prostředí aktivuješ (`.\.venv\Scripts\Activate.ps1`), stačí psát jen `git-pulse`.

### 4. Zástupce na plochu

Klikni pravým tlačítkem na `git-pulse-launcher.bat` → *Zobrazit další možnosti* → *Odeslat* → *Plocha (vytvořit zástupce)*. Pak spouštíš git-pulse rovnou z plochy.

### 5. Když něco nefunguje

| Problém | Řešení |
|---|---|
| `.bat` napíše *Python 3.11+ was not found on PATH* | Nainstaluj Python s volbou „Add python.exe to PATH“, nebo ji doplň přes *Modify* v instalátoru. Pak `.bat` spusť znovu. |
| Okno spouštěče se neotevře | Smaž složku `.venv` v projektu a spusť `.bat` znovu. Prostředí se vytvoří od začátku. |
| *Not a git repository* | Vybraná složka není Git repozitář (nemá v sobě `.git`). Vyber kořenovou složku projektu. |
| PowerShell odmítne `Activate.ps1` | Použij plnou cestu `.\.venv\Scripts\git-pulse.exe`, nebo spouštěj přes `.bat`. |
| Port 8765 je obsazený | Nic nedělej, server si sám vybere volný port a otevře správnou adresu. |
| První analýza velkého repozitáře trvá několik sekund | Je to normální: Git musí spočítat všechny diffy. Další běhy načítají z cache v `.git/git-pulse-cache.json` a trvají zlomek sekundy. |
| Report je příliš velký na poslání e-mailem | Vygeneruj ho s `--cdn`: Chart.js se pak načte z internetu a soubor bude asi o 200 kB menší. |

## Instalace pro vývoj

```bash
pip install -e ".[dev]"      # včetně pytest
pytest -q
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
| `--cdn` | | Chart.js z CDN místo vložení do reportu (menší soubor, potřebuje internet) |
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

**HTML** (jeden soubor, tmavé UI, Chart.js a styly vložené přímo v souboru, data jako JSON):
- KPI karty a polokruhový ukazatel Bus Factoru,
- koláčový graf vlastnictví a sloupcový graf commitů podle autorů (barva patří autorovi napříč grafy),
- interaktivní heatmapa 7×24 s tooltipy a filtrem podle autora, statistiky se přepočítají,
- graf commitů po měsících,
- vyhledávatelné a řaditelné tabulky Hotspots, Knowledge Silos (filtr „vlastník neaktivní“) a Autorů.

Report je soběstačný a funguje i bez internetu (asi 500 kB). S `--cdn` se Chart.js načte z jsDelivr a soubor je o 200 kB menší.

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
  entry.py           # vstup pro git-pulse.exe (dvojklik = launcher, jinak CLI)
  templates/         # report, GUI, chybová stránka a _utilities.css
  static/            # vložený Chart.js (MIT)
  cli.py, __main__.py
tests/
packaging/build.py           # sestaví wheel, exe, zip a SHA256SUMS (lokálně i v CI)
packaging/git_pulse_exe.py   # vstupní skript pro PyInstaller
build-exe.bat                # spustí packaging/build.py ve .venv
.github/workflows/           # CI testy a automatické vydání po pushnutí tagu
```
