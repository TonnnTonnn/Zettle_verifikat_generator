# Zettle bokföringsunderlag

Programmet hittar en Zettle-utbetalning och skapar ett bokföringsunderlag som PDF och ZIP.

## Innan du börjar

Du behöver:

- Python 3.11 eller senare.
- Zettle `Client ID` (API-ID).
- En Zettle `API key` med behörigheterna `READ:FINANCE`, `READ:PURCHASE` och `READ:PRODUCT`.

Kör kommandona nedan från projektmappen, alltså mappen där `app.py` finns.

## 1. Skapa en virtuell miljö – endast första gången

```bash
python3 -m venv .venv
```

Detta behöver du inte göra igen när den virtuella miljön redan finns.

## 2. Aktivera den virtuella miljön

Gör detta varje gång du öppnar en ny terminal:

```bash
source .venv/bin/activate
```

När miljön är aktiv syns ofta `(.venv)` i början av terminalraden.

## 3. Installera krav och paket

Gör detta första gången och igen om `requirements.txt` ändras:

```bash
python -m pip install -r requirements.txt
```

## 4. Starta programmet

```bash
streamlit run app.py
```

Programmet öppnas normalt automatiskt i webbläsaren. Om det inte gör det, öppna adressen som visas i terminalen.

## 5. Använd programmet

1. Fyll i `Client ID` (API-ID) och `API key` i vänsterspalten.
2. Fyll i datum och/eller belopp från bankkontot.
3. Du kan söka med datum eller utan datum:
   - Med datum: låt `Sök med datum` vara ikryssad och välj datum.
   - Utan datum: ta bort krysset vid `Sök med datum` och skriv in beloppet.
4. Klicka på `Hitta payout och skapa färdig PDF`.
5. Om flera utbetalningar hittas, välj den som stämmer med bankkontot.
6. PDF och ZIP sparas i mappen `generated_reports` och kan även laddas ned från webbsidan.

Beloppet kan skrivas till exempel som `14 862,80`. Ange minst datum eller belopp. Datum och belopp tillsammans ger säkrast sökning.

## 6. Avsluta programmet

Gå tillbaka till terminalen där programmet körs och tryck:

```text
Ctrl+C
```

Avsluta därefter den virtuella miljön med:

```bash
deactivate
```

Nästa gång du kör programmet börjar du på steg 2.
