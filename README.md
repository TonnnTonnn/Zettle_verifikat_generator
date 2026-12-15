# Zettle bokföringsunderlag

Detta program körs lokalt och skapar ett bokföringsunderlag per Zettle `PAYOUT`.

Programmet är gjort för arbetsflödet där du ser en Zettle utbetalning på bankkontot och vill få fram vilket Zettle underlag som hör till just den insättningen.

## Snabbaste arbetsflödet

1. Starta programmet.
2. Ange Zettle Client ID och API key.
3. Ange datumet som syns på bankkontot, beloppet eller båda.
4. Klicka på `Hitta payout och skapa underlag`.
5. Programmet söker Finance API efter motsvarande negativa `PAYOUT`.
6. När en unik payout hittas identifieras Finance transaktionerna sedan föregående payout.
7. Payment UUID matchas mot underliggande Purchase API kvitton.
8. De faktiska försäljningsdagarna tas från de matchade kvittona.
9. Ett färdigt PDF underlag och ett komplett ZIP arkiv skapas.

Om flera payouts matchar väljer programmet inte åt dig. Du får välja mellan de konkreta kandidaterna innan rapporten skapas.

## Sökning från bankkontot

### Datum

Om du anger ett bankdatum söker programmet först efter en Zettle payout med exakt samma datum i svensk tidszon. Om ingen sådan payout finns visas bara payouts inom tre kalenderdagar från bankdatumet.

Detta gör att en bankbokföringsdag som avviker något från Zettles payout datum fortfarande kan hittas utan att programmet automatiskt gissar mellan flera möjliga payouts.

### Belopp

Om du anger ett belopp matchas det exakt till öret mot Zettles payout belopp. Du kan skriva exempelvis:

```text
14862,80
14 862,80
14.862,80 kr
14862.80
```

### Datum och belopp tillsammans

Detta är den säkraste sökningen. Beloppet måste matcha exakt och datum används för att avgränsa vilken payout det gäller.

## Vad rapporten visar

Rapporten innehåller bland annat:

1. Datum och belopp som du angav från bankkontot.
2. Zettles payout datum och payout UUID.
3. Vilka försäljningsdagar som ingår i payouten.
4. Payout belopp.
5. Betalningar.
6. Zettle avgifter.
7. Övriga Finance API transaktioner.
8. Avstämningsdifferens.
9. Försäljning per dag.
10. Moms per momssats.
11. Betalningstyper.
12. Försäljning per kategori, till exempel öl, sprit, cider och mat.
13. Produkter, varianter och kategorier.
14. Underliggande purchase UUID och kvittonummer.
15. Konteringsförslag baserat på konton du själv anger.
16. Rå Finance och Purchase JSON i ZIP paketet.
17. CSV filer för moms, produkter, kategorier, dagssummor och kontering.
18. SHA256 manifest för filerna i ZIP paketet.

## Hur payouten kopplas till försäljningen

För vald payout hämtar programmet Finance API transaktionerna mellan föregående payout och vald payout. Det summerar `PAYMENT`, `PAYMENT_FEE`, andra Finance transaktioner och själva `PAYOUT`.

Finance API betalningarnas `originatingTransactionUuid` matchas mot `payments[].uuid` i Purchase API. Försäljningsdagarna i PDF rapporten kommer därefter från tidsstämplarna på de matchade Purchase API kvittona.

Det betyder att en måndagsutbetalning exempelvis kan ge följande i rapporten:

```text
Bankutbetalning: 11 maj 2026

Försäljningsdagar som ingår:
8 maj 2026
9 maj 2026
10 maj 2026
```

Programmet utgår alltså från payouten och dess faktiska Finance transaktioner, inte från ett antagande om att en viss kalenderperiod alltid hör till en viss utbetalning.

## Viktig kontrollregel

Programmet markerar bara ett underlag som `AVSTÄMD` när följande gäller samtidigt:

1. Finance transaktionerna mellan föregående payout och vald payout summerar till exakt noll inklusive payout.
2. Matchade Purchase API köp summerar till samma belopp som Finance API `PAYMENT`.
3. Alla Finance API betalningar i payout intervallet har matchats mot Purchase API.
4. Inget matchat purchase innehåller en delbetalning som ligger utanför den valda payout gruppen.

Om något av detta inte stämmer markeras rapporten `KONTROLL KRÄVS`.

## API:er och behörigheter

Programmet använder Zettles officiella API:er:

1. OAuth assertion grant med `client_id` och API key.
2. Finance API med `READ:FINANCE`.
3. Purchase API med `READ:PURCHASE`.
4. Product Library API med `READ:PRODUCT` för kategorier.

Skapa API key med minst:

```text
READ:FINANCE
READ:PURCHASE
READ:PRODUCT
```

`READ:PRODUCT` behövs bara för produktkategorier. Finance och Purchase behövs för payout avstämningen.

API key och Client ID matas in i webbgränssnittet. Programmet skriver inte nyckeln till rapportfilerna.

## Produktkategorier

Purchase API innehåller produktnamn, variant, moms och belopp, men den dokumenterade purchase modellen innehåller inte en separat historisk kategorietikett. Programmet hämtar därför produktens kategori från aktuell Product Library och Zettles kategorilista.

Om en kategori har ändrats efter försäljningen kan kategorikolumnen därför skilja sig från en historisk Zettle rapport. Detta påverkar inte payout eller momsavstämningen.

## Kontomappning

Programmet väljer inte BAS konton automatiskt. Du anger själv bankkonto, avgiftskonto, försäljningskonto per momssats och utgående momskonto per momssats.

Om ett konto lämnas tomt skapas ändå belopp och konteringstext men kontonumret lämnas tomt.

## Installation

Kräver Python 3.11 eller senare.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app.py
```

## Demo utan API key

```bash
python demo_generate.py
```

Demon simulerar försäljning fredag, lördag och söndag som betalas ut på måndagen. Den skapar en demo PDF och ett ZIP paket i `demo_output/`.

## Begränsning

Datum och belopp från bankkontot matas in av användaren. Programmet läser inte bankkontot direkt. Zettle payouten och de underliggande Zettle transaktionerna hämtas däremot via API.

Programmet är ett verktyg för att skapa och kontrollera bokföringsunderlag. Det ersätter inte ditt bokföringssystems verifikationsserie, arkiveringsrutiner eller en bedömning av vilka konton som gäller för din verksamhet.

## Version 4: var hamnar PDF-filen?

När en payout hittas och rapporten skapas händer två saker samtidigt:

1. Programmet visar en tydlig sektion `Klart - bokföringsunderlaget är skapat` längst ned i webbsidan, med knappar för PDF och ZIP.
2. Samma filer sparas automatiskt i mappen `generated_reports` bredvid `app.py`.

Exempel:

```text
zettle_bookkeeping_v4/
    app.py
    generated_reports/
        zettle_2026_05_11_1486280_<payout-id>.pdf
        zettle_2026_05_11_1486280_<payout-id>.zip
```

Du behöver alltså inte leta efter en fil efter meddelandet om Finance API. I version 4 söker du direkt med bankdatum, belopp eller båda och programmet går vidare till PDF-generering när en entydig payout hittas. Om flera payouts matchar visas de och du väljer rätt payout innan PDF-filen skapas.


## Version 4.1: Finance API responseformat

Finance API klienten accepterar nu båda svarformerna som förekommer i Zettles dokumentation: en top level JSON array och ett objekt med `data` array. Detta förhindrar att giltiga Finance transaktioner felaktigt tolkas som en tom lista.

## Version 4.2

Fixes Purchase API HTTP 400 errors caused by requesting data before Zettle's rolling three-year purchase-history limit. The app now requests only the purchase period surrounding the Finance transactions for the selected payout, with a two-day buffer because Finance transaction timestamps can occur hours after the actual purchase. The API client also clamps the request start to the current three-year retention boundary.

## Projektstruktur

```text
app.py                    Streamlit-webbgränssnitt
demo_generate.py          Offline-demo utan Zettle API
example_accounts.json     Mall för kontomappning
requirements.txt          Runtime-beroenden
tests/                    Tester för sökning och avstämning
zettle_bookkeeping/       API-, avstämnings-, rapport- och exportlogik
demo_output/              Skapas av demon och ignoreras av Git
generated_reports/        Skapas av appen och ignoreras av Git
```

## Utveckling och tester

Skapa en virtuell miljö och installera både runtime- och utvecklingsberoenden:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

Kör sedan testerna:

```bash
python -m pytest -q
```

Starta webbappen lokalt med:

```bash
streamlit run app.py
```

Använd `python demo_generate.py` om du vill kontrollera PDF- och ZIP-exporten utan API-nyckel eller nätverksåtkomst.

## Publicera projektet på GitHub

Projektet innehåller ingen API-nyckel eller annan hemlighet. Lägg ändå aldrig in riktiga API-nycklar, bankunderlag eller genererade rapporter i Git. `.gitignore` utesluter virtuella miljöer, cachefiler, lokala inställningar, `demo_output/` och `generated_reports/`.

Skapa först ett tomt repository på GitHub, utan att lägga till en extra README där. Kör sedan följande i projektmappen och byt ut URL:en mot ditt repository:

```bash
git init
git add README.md .gitignore requirements.txt requirements-dev.txt app.py demo_generate.py example_accounts.json tests zettle_bookkeeping
git commit -m "Initial commit"
git branch -M main
git remote add origin https://github.com/<användare>/<repository>.git
git push -u origin main
```

Om du använder GitHub CLI kan repositoryt skapas och pushas med:

```bash
gh repo create <repository> --private --source=. --remote=origin --push
```

Välj `--public` i stället om projektet ska vara offentligt. Kontrollera alltid att `git status` inte visar lokala rapporter eller hemligheter innan du pushar.
