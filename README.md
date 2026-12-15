# Zettle bokföringsunderlag

Programmet hittar en Zettle-utbetalning och skapar ett bokföringsunderlag som PDF och ZIP.

## 1. Kopiera repot till datorn

Projektet kopieras med Git. Det kallas att klona ett repository.

1. Installera Git om det inte redan finns på datorn. På Mac kan du skriva `git --version` i Terminalen. Om Git saknas visas normalt en ruta där du kan installera det.
2. Öppna Terminal.
3. Gå till den mapp där projektet ska sparas. Exempel:

```bash
cd ~/Documents
```

4. Klona projektet:

```bash
git clone https://github.com/TonnnTonnn/Zettle_verifikat_generator.git
```

5. Gå in i projektmappen:

```bash
cd Zettle_verifikat_generator
```

Kontrollera att filen `app.py` finns i mappen. Alla kommandon nedan ska köras när Terminalen står i projektmappen.

När du senare vill hämta nya ändringar från GitHub kör du följande i samma projektmapp:

```bash
git pull
```

## Innan du börjar

Du behöver:

- Python 3.11 eller senare.
- Zettle `Client ID` (API-ID).
- En Zettle `API key` med behörigheterna `READ:FINANCE`, `READ:PURCHASE` och `READ:PRODUCT`.

Kör kommandona nedan från projektmappen, alltså mappen där `app.py` finns.

## 2. Skapa en virtuell miljö – endast första gången

```bash
python3 -m venv .venv
```

Detta behöver du inte göra igen när den virtuella miljön redan finns.

## 3. Aktivera den virtuella miljön

Gör detta varje gång du öppnar en ny terminal:

```bash
source .venv/bin/activate
```

När miljön är aktiv syns ofta `(.venv)` i början av terminalraden.

## 4. Installera krav och paket

Gör detta första gången och igen om `requirements.txt` ändras:

```bash
python -m pip install -r requirements.txt
```

## 5. Starta programmet

```bash
streamlit run app.py
```

Programmet öppnas normalt automatiskt i webbläsaren. Om det inte gör det, öppna adressen som visas i terminalen.

## 6. Använd programmet

1. Fyll i `Client ID` (API-ID) och `API key` i vänsterspalten.
2. Fyll i datum och/eller belopp från bankkontot.
3. Du kan söka med datum eller utan datum:
   - Med datum: låt `Sök med datum` vara ikryssad och välj datum.
   - Utan datum: ta bort krysset vid `Sök med datum` och skriv in beloppet.
4. Klicka på `Hitta payout och skapa färdig PDF`.
5. Om flera utbetalningar hittas, välj den som stämmer med bankkontot.
6. PDF och ZIP sparas i mappen `generated_reports` och kan även laddas ned från webbsidan.

Beloppet kan skrivas till exempel som `14 862,80`. Ange minst datum eller belopp. Datum och belopp tillsammans ger säkrast sökning.

## 7. Avsluta programmet

Gå tillbaka till terminalen där programmet körs och tryck:

```text
Ctrl+C
```

Avsluta därefter den virtuella miljön med:

```bash
deactivate
```

Nästa gång du kör programmet börjar du på steg 3. Om du klonar projektet på nytt behöver du börja om från steg 1.

## Projektstruktur

```text
app.py                    Startar Streamlit-gränssnittet
src/zettle_bookkeeping/   Programmets Python-kod
examples/                 Demo och exempelfiler
tests/                    Automatiska tester
pyproject.toml            Projektets installation och metadata
requirements.txt          Installation för vanlig användning
requirements-dev.txt      Installation för utveckling och tester
```

## Valfritt: kör testerna

Tester behövs inte för att använda programmet. De är till för att kontrollera att koden fortfarande fungerar efter ändringar.

Aktivera först den virtuella miljön enligt steg 3 och installera sedan utvecklingspaketen:

```bash
python -m pip install -r requirements-dev.txt
```

Kör testerna med:

```bash
python -m pytest -q
```

GitHub kör också testerna automatiskt när koden ändras. Detta kräver ingen åtgärd när du använder programmet.

## Valfritt: kör offline-demon

Demon använder inga API-nycklar och hämtar inget från Zettle. Den skapar exempel på PDF och ZIP:

```bash
python examples/demo_generate.py
```

Filerna sparas i `demo_output/`.
