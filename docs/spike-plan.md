# Spike: avtalsextraktion + datummotor ("Drop & Forget Contract Tracker")

## Context

Affärsidén bygger på ett löfte: ett signerat B2B-avtal ska bli rätt uppsägningsdeadline i kalendern, och ingen ska behöva logga in. Den största risken ligger i kedjan AI-extraktion → datumberäkning. Webhooks, Graph/Google-kalender och S3 är däremot beprövad teknik. Ett fel i datummotorn är värre än ingen tjänst alls, eftersom kunden litar på datumet och missar det riktiga.

Spiken validerar därför kärnkedjan innan något annat byggs. Samma arbetssätt användes med OCR-spiken i kvitto-projektet. Målet är ett **GO/NO-GO med mätdata** och en lista krav för nästa delprojekt.

Följande byggs **inte** i spiken: FastAPI-webhooks, inbound e-post, idempotensdatabas, Graph- och Google-API:erna, S3, Slack/e-post-notiser och granskningsvyn. De ersätts av ett CLI och en `.ics`-fil.

## Designkorrigeringar mot specen

1. **Kalenderdatum, inte UTC.** Uppsägningsdatum är juridiska kalenderdatum. Motorn räknar med `datetime.date` och `dateutil.relativedelta`. Kalendern får heldagshändelser (`DATE`-värden i ics) utan klockslag. Tidszonen `Europe/Stockholm` blir aktuell först för klockslagsbaserade påminnelser i nästa delprojekt.
2. **Uppsägningstiden har en enhet.** `notice_period: {value, unit: "days" | "months"}`. Tre månader räknas som kalendermånader och inte som 90 dagar.
3. **Förlängningsperioden läggs till.** `renewal_term_months` behövs för att räkna ut deadlines i nästa period när `auto_renews` är sant.
4. **Tvivelsfall ger det tidigare datumet.** Deadline är avtalets sista giltiga dag minus uppsägningstiden. Exempel: avtalet börjar 2026-01-01 och löper 36 månader, alltså till och med 2028-12-31. Med tre månaders uppsägningstid blir deadline **2028-09-30**. Vid månadsslut klipper `relativedelta` till sista dagen i månaden. Konventionen dokumenteras och testas.
5. **Händelser.** En varning 14 dagar före deadline, och händelsen "Sista dagen att säga upp avtal med X" **på själva deadlinedatumet**, som är sista giltiga dag. Vi tolkar "dagen innan fönstret stänger" i specen på det sättet. Datum som faller på en helg flyttas inte i spiken.
6. **Modellens egen säkerhetsbedömning är inte ensam grind.** Om modellen inte hittar ett fält sätter den `None` i stället för att gissa. Granskningsgrinden kombinerar regelbaserade kontroller med `extraction_confidence`. Se steg 4.
7. **Structured outputs i stället för tvingad Tool Use.** Tvingad `tool_choice` ger fel 400 på Opus 5.5 och Fable 5.1. Spiken kör via `claude -p --json-schema`, med Pydantic-schemat som JSON Schema, på ditt abonnemang utan API-nyckel. Extraktionen ligger bakom en enda funktion, så produktionsversionen kan byta till `client.messages.parse()` i Anthropic SDK. Produktionsversionen **kräver** en API-nyckel, eftersom en SaaS inte får köras på ett personligt abonnemang.

## Projekt

- **Plats:** ny mapp `~/contract-tracker` (arbetsnamn), med `git init` och en egen venv via `python3 -m venv`. `uv` finns inte installerat.
- **Session:** efter uppsättningen bör vi fortsätta i en ny session som öppnas i mappen. Det följer regeln om en session per repo.
- **Beroenden:** `pydantic`, `python-dateutil`, `pypdf`, `icalendar`, `pytest`, `mypy`.

```
contract-tracker/
  pyproject.toml
  src/contract_tracker/
    models.py          # Pydantic: ContractTerms, NoticePeriod, FinancialMilestone
    date_engine.py     # ren funktion: ContractTerms -> list[CalendarEvent]
    review_gate.py     # ContractTerms + källtext -> ReviewDecision(ok | needs_review, reasons)
    extraction.py      # text/PDF -> ContractTerms (claude -p --json-schema)
    calendar_export.py # events -> .ics
    cli.py             # python -m contract_tracker avtal.pdf
  tests/test_date_engine.py, tests/test_review_gate.py
  corpus/*.txt + corpus/expected/*.json   # syntetiska avtal + facit
  scripts/evaluate.py
  docs/spike-resultat.md
```

## Byggordning

1. **Uppsättning.** Mapp, `git init`, venv, `pyproject.toml` och en tom paketstruktur.
2. **`models.py`.** Fälten ur specen, justerade enligt korrigeringarna: `counterparty_name`, `effective_date: date`, `initial_term_months`, `notice_period`, `auto_renews`, `renewal_term_months`, `termination_clause_quote` (ordagrant citat), `financial_milestones`, `extraction_confidence` (0–1). Obligatoriska fält är `Optional` i extraktionsschemat, så att "hittades inte" kan uttryckas.
3. **`date_engine.py` med TDD, helt utan AI.** Testfallen omfattar:
   - grundfallet ovan
   - uppsägningstid i dagar och i månader
   - start den 31:a och skottdagen den 29 februari
   - avtal som inte förlängs automatiskt: bara slutdatum, inga uppsägningshändelser
   - förlängningsperioder: de två första perioderna
   - uppsägningstid som är längre än eller lika med löptiden: fel
4. **`review_gate.py` med TDD.** Resultatet blir `needs_review` om minst ett av följande gäller:
   - ett obligatoriskt fält är `None`
   - Pydantic-valideringen misslyckas
   - `termination_clause_quote` saknas i källtexten efter normalisering av blanksteg
   - konfidensen är under 0.85
   - någon rimlighetskontroll slår till: deadline har redan passerat, uppsägningstiden är längre än eller lika med löptiden, eller `effective_date` ligger mer än 10 år bort
5. **Syntetisk corpus: cirka 12 svenska avtal, facit skrivs först.** Fallen:
   - standardavtal på 36 månader med 3 månaders uppsägning och förlängning med 12 månader
   - uppsägningstid i dagar
   - tidsbestämt avtal utan förlängning
   - startdatum som skiljer sig från signeringsdatum
   - start vid månadsslut
   - utskrivna tal, t.ex. "sex (6) månader", och datum som "1 mars 2026"
   - KPI-indexering som ekonomiskt åtagande
   - motstridiga klausuler, där §5 och bilagan anger olika uppsägningstid (ska ge `needs_review`)
   - uppsägningsklausul som saknas (ska ge `needs_review`)
   - ändringsavtal som ersätter en klausul
   - engelskt avtal
   - uppsägning som gäller "varje avtalsårs utgång"

   Varje facit anger förväntade fält, förväntad deadline och om avtalet ska till granskning.
6. **`extraction.py`.** Läser text med `pypdf` för PDF-filer och direkt för `.txt`. Kör sedan `claude -p --model opus --json-schema <schema> --tools "" --setting-sources ""`, samma isolerade anrop som i `~/adversarial-rag/adversarial_rag.py` (`ask()`), och validerar svaret mot Pydantic-modellen. Prompten säger att modellen bara ska extrahera regler, aldrig räkna datum, och att den ska svara `null` hellre än gissa.
7. **`scripts/evaluate.py`.** Kör hela corpusen 3 gånger för att mäta variation, cirka 36 anrop mot din kvot. Mått:
   - träffsäkerhet per fält
   - exakt rätt deadlinedatum
   - hur väl grinden fångar avtalen som ska till granskning (precision och recall)
   - **huvudmåttet: tysta fel, dvs. fel deadline utan `needs_review`. Det måste bli 0.**
8. **Valfritt, bara om steg 7 ger tysta fel.** Ett granskningssteg i B-stil från `adversarial_rag`, där en andra modell jämför extraherade fält med källtexten. Vi mäter om det tar ner de tysta felen.
9. **`docs/spike-resultat.md`.** Resultattabell, GO/NO-GO och krav för nästa delprojekt, t.ex. ingestion eller kalender-API.

## Verifiering

- `pytest` är grönt för datummotorn och grinden, och de testerna körs helt utan AI.
- `mypy --strict src/` ger inga fel.
- `python -m contract_tracker corpus/01_standard.txt` skriver ut händelserna och en `.ics`-fil. Importera filen i Kalender.app och kontrollera att datumen hamnar på rätt dag.
- `python scripts/evaluate.py` visar 0 tysta fel över 3 körningar. Varje avvikelse från facit läses manuellt.
- Förbehåll i resultatet: de syntetiska avtalen är skrivna av oss, så mätningen visar hur väl systemet klarar våra egna kantfall, inte verkliga avtal. Innan kunder kopplas på krävs en kontroll mot riktiga avtal.
