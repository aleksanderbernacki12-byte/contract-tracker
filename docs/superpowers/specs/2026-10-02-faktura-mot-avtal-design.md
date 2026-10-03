# Design: faktura mot avtal, spike

**Datum:** 2026-10-02
**Bygger på:** spiken (`docs/spike-plan.md`, `docs/spike-resultat.md`) och mejldemon (`docs/superpowers/specs/2026-10-01-mejldemo-design.md`). Datummotorn, granskningsgrindens citatkontroll och `claude -p`-anropet återanvänds.

## Bakgrund

Produkten ska bli en global B2B-SaaS med arbetsnamnet Forwardly. Den ska ha några få smala funktioner på en gemensam motor: dokument in via mejl, AI som föreslår, kod som kontrollerar och en människa som granskar det oklara. Affärsmodellen börjar med självbetjäning via mejl och växer mot säljdrivna integrationer.

Avtalsbevakning ensam har troligen lågt värde per kund. Kontroll av fakturor mot avtal gör att värdet går från "påminnelse" till "pengar tillbaka", och den bygger på avtalsdata vi redan läser ut. Den största osäkerheten är marknaden, inte tekniken: händer avvikelser tillräckligt ofta och är de värda tillräckligt mycket? Därför är målet en liten spike plus ett verktyg för concierge. Kundsamtalen avgör om funktionen byggs ut.

## Mål

1. Visa att motorn kan kontrollera en faktura mot ett avtal **utan tysta fel**.
2. Ge operatören ett CLI-verktyg för att köra concierge i kundsamtal.

## Omfattning

**Ingår:**

| Kontroll | Exempel |
|---|---|
| Fel pris mot avtalet | Avtalet anger 4 200 kr/mån, fakturan 4 600 kr. |
| Höjning utöver indexklausulen | KPI steg 2,1 %, men priset höjdes med 6 %. |
| Fakturering utanför avtalsperioden | Avtalet sades upp till 31 mars, men fakturan avser april. |

**Ingår inte:**
- Rabatter och volymvillkor.
- Ändringar i mejlboten.
- E-fakturor i XML (Peppol) och inskannade fakturor. Bara PDF med textlager och `.txt` stöds.
- Kontroll av mängder och moms. Belopp jämförs exklusive moms.
- Indexkällor för andra länder än Sverige. Gränssnittet ska dock tillåta dem.
- Pro rata-beräkning för delperioder och för perioder som spänner över en justeringsdag. Sådana fakturor går till granskning.

**Språk:** rapporten skrivs på svenska under concierge-fasen.

## Beslut

| Fråga | Beslut |
|---|---|
| Första steget | En spike med concierge. Kundsamtalen avgör om funktionen byggs ut. |
| Arkitektur | Separat prisextraktion, separat fakturaextraktion och kontroll i ren kod (alternativ 1). Den validerade deadlineprompten ändras inte. |
| Radkoppling | Modellen föreslår vilken avtalsrad varje fakturarad hör till. Koden räknar på beloppen. |
| Indexvärden | En lokal tabell med riktiga värden från SCB:s öppna API, sparade med källa och hämtdatum, bakom gränssnittet `IndexSource`. |
| Uppsägning | Operatören anger `--terminated-per` när avtalet är uppsagt, eftersom det inte framgår av avtalet. |
| Koppling faktura–avtal | Motpartens namn eller organisationsnummer. Osäker koppling går till granskning. |

## Flöde

```
avtal ──▶ prisextraktion (AI) ──▶ PriceTerms ─────────────┐
avtal ──▶ villkorsextraktion (befintlig) ──▶ ExtractedTerms ┤
faktura + avtalets prisrader ──▶ fakturaextraktion (AI) ──▶ InvoiceData ┤
                                                          ▼
                                 kontroll (kod): motpart, tillåtet pris, period
                                                          ▼
                                 granskningsgrind ──▶ granskning med förklaring
                                                          │ ok
                                                          ▼
                                 rapport: inga avvikelser / avvikelse
```

## Komponenter

De nya modulerna ligger i `src/contract_tracker/invoices/`.

| Modul | Ansvar | Gränssnitt |
|---|---|---|
| `price_models` | Datamodeller. Alla belopp är `Decimal`. | `PriceTerms`: prisrader (beskrivning, belopp, valuta, enhet `month`/`quarter`/`year`/`hour`/`item`/`one_off`, citat), `Indexation \| None`, `ambiguities`, `notes`, `extraction_confidence`. `Indexation`: indexserie, basmånad, justeringsdag, jämförelsemånad (månad och årsförskjutning), metod (`from_base` eller `stepwise`), tak och golv i procent per justering, citat. `InvoiceData`: leverantörsnamn, organisationsnummer, fakturanummer, fakturadatum, periodens start och slut, valuta, rader (beskrivning, antal, á-pris, belopp exklusive moms, föreslagen avtalsrad eller ingen, säker eller osäker koppling), `ambiguities`, `extraction_confidence`. |
| `price_extraction` | Läser ut avtalets prisvillkor i ett eget anrop. | `PriceExtractor.extract(contract_text) -> PriceTerms` |
| `invoice_extraction` | Läser ut fakturan och föreslår radkoppling. | `InvoiceExtractor.extract(invoice_text, price_terms) -> InvoiceData` |
| `index_source` | Indexvärden per serie och månad. | `IndexSource.value(series, year, month) -> Decimal \| None`. `LocalIndexTable` läser en CSV under `data/index/`. |
| `invoice_check` | Kontroll i ren kod. | `check(price_terms, contract_terms, invoice, index_source, terminated_per) -> CheckResult` med en lista `Finding` (typ, rad, fakturerat, tillåtet, differens, beräkning, citat). |
| `invoice_gate` | Avgör om resultatet ska granskas. | `assess(extracted, price_terms, invoice, contract_text, index_source, terminated_per) -> Assessment`. Den tar deadlinevillkoren, kör kontrollen och avgör om resultatet ska granskas. |
| `__main__` | CLI. | `python -m contract_tracker.invoices check --contract <fil> --invoice <fil> [--terminated-per ÅÅÅÅ-MM-DD]` |

**Omstrukturering:** `ClaudeCliExtractor` är i dag bunden till `ExtractedTerms`. Själva `claude -p`-anropet bryts ut så att det tar schema och systemprompt som parametrar. Deadlineextraktionen fungerar som förut, och de befintliga testerna ska fortsätta passera utan ändringar.

## Regler i kontrollen

**Pris:**
- Tillåtet pris är ett tak. Bara fakturerat pris över det tillåtna plus 1 kr räknas som avvikelse. Lägre pris flaggas inte.
- För fasta avgifter (`month`, `quarter`, `year`, `one_off`) jämförs radbeloppet. För `hour` och `item` jämförs á-priset, och differensen redovisas som á-differens × antal. En rad med enheten `hour` eller `item` utan á-pris på fakturan går till granskning.
- Olika valuta på faktura och avtal går till granskning, utan omräkning.
- Efter kodgranskning (2026-10-03) går även detta till granskning:
  - Flera fakturarader mot samma fasta avgift eller engångsavgift. Annars passerar dubbeldebitering, eftersom varje rad jämförs mot hela periodens belopp.
  - Kreditrader med negativt belopp.
  - Á-pris × antal som inte stämmer med radbeloppet.
  - Ett angivet antal på en fast avgift som varken är 1 eller periodens längd i avgiftens enhet.
  - En fakturarad som modellen är osäker på, även när modellen föreslår att raden saknas i avtalet.
  - En fakturerad enhet som skiljer sig från avtalets, till exempel dagar mot timpris. Fakturaprompten markerar sådana rader som osäker koppling.

**Index:**
- Koden räknar fram tillåtet pris justering för justering, från avtalets startdatum till fakturaperiodens start.
- `from_base`: avtalspris × index(jämförelsemånad) / index(basmånad), begränsat av tak och golv.
- `stepwise`: vid varje justeringsdag multipliceras priset med index(aktuell jämförelsemånad) / index(föregående jämförelsemånad), begränsat av tak och golv för just den justeringen.
- Ett indexvärde som saknas i tabellen ger granskning.
- Avrundningsband: SCB publicerar årsförändringen avrundad till en decimal, och leverantörer avrundar ofta priset till hela kronor. På indexerade rader går en överdebitering inom 0,05 % av á-priset plus 1 kr per justering till granskning i stället för att rapporteras som avvikelse. (Beslut 2026-10-03, efter kodgranskning: en falsk anklagelse är lika allvarlig som en missad avvikelse.)
- Klausuler som inte går ihop ger granskning: jämförelsemånad som inte ligger före justeringen, basmånad som inte ligger före första jämförelsemånaden, stegvis justering med en basmånad som motsäger årlig förändring, tak under golv eller negativt tak, samt första justering som inte ligger efter avtalets start.
- Indexserien SE_KPI (1980=100) består av SCB:s tabell KPItotM till och med 2025-12 och SCB:s ombasade fortsättning (KPI2020M1980) från 2026-01, eftersom SCB bytte basår till 2020=100 från 2026.

**Period:**
- En faktura som avser tiden före avtalets startdatum är en avvikelse.
- Med `--terminated-per` är en faktura som avser tiden efter uppsägningsdatumet en avvikelse.
- Ett tidsbestämt avtal utan förlängning ger avvikelse för tid efter slutdatumet, som räknas fram av datummotorn.

**Utfall:**

| Utfall | När |
|---|---|
| Inga avvikelser | Varje rad är inom tillåtet pris, och perioden ligger inom avtalet. |
| Avvikelse | Minst en rad över taket, eller en period utanför avtalet. |
| Granskning | Grinden stoppar. Rapporten visar vad som saknas. |

En fakturarad som inte kopplas till någon avtalsrad visas som "ej avtalad rad, kontrollera" i båda de två första utfallen. Den räknas aldrig som en överdebitering.

## Granskningsgrind

Grinden stoppar när något av följande gäller:
- `PriceTerms.ambiguities` eller `InvoiceData.ambiguities` inte är tom.
- Säkerheten för någon av extraktionerna ligger under tröskeln. Samma värde som idag, 0,85, används tills det kalibrerats.
- Ett citat inte finns ordagrant i avtalstexten (efter normalisering av blanksteg, som idag).
- Indexserien inte finns i tabellen, eller klausulen saknar basmånad eller jämförelsemånad.
- Motparten på fakturan inte matchar avtalet på organisationsnummer, eller på namn när organisationsnummer saknas. Namn jämförs efter normalisering av versaler, blanksteg och bolagsform (AB, Aktiebolag, Ltd, Limited, Inc). Allt annat än exakt likhet efter normaliseringen går till granskning.
- Någon radkoppling är markerad som osäker.
- Fakturan saknar period, avser en delperiod eller spänner över en justeringsdag.
- Fakturans valuta skiljer sig från avtalets.
- En rad med enheten `hour` eller `item` saknar á-pris.
- Efter kodgranskning (2026-10-03) stoppar grinden även i följande fall:
  - Ingen fakturarad kunde jämföras med avtalet, till exempel en tom faktura eller bara rader som saknas i avtalet.
  - Ett citat är kortare än 8 tecken.
  - Ett belopps heltalsdel finns inte bland talen i radens citat.
  - Avtalstexten nämner KPI eller index, men ingen indexklausul lästes ut.
  - Fakturadatum ligger utanför fönstret från periodens start minus ett år till periodens slut (eller start, om slut saknas) plus ett år.
  - Avtalets startår står inte i avtalstexten.
  - Leverantören i prisvillkoren är inte den motpart som villkorsextraktionen hittade.

## Fel

Om ett AI-anrop misslyckas skriver CLI:t ut felet och avslutar med en felkod. Operatören kör om, och ingen automatisk omförsökslogik finns.

## Testning och utvärdering

**Enhetstester (TDD)** för `invoice_check`, `invoice_gate` och `index_source`:
- tak och golv
- `from_base` mot `stepwise`
- fast avgift mot timpris
- avrundning under 1 kr
- olika valuta
- period före start, efter slut och efter uppsägning
- faktura som spänner över en justeringsdag
- saknat indexvärde

**Syntetisk korpus** (`corpus-invoices/`): cirka 12 par av avtal och fakturor, med facit skrivet innan någon AI körs. Befintliga avtal med indexklausul återanvänds där det går. Korpusen ska innehålla:
- ren faktura före och efter en justering
- fel fast avgift
- höjning över index
- överskridet tak
- för högt timpris
- fakturering efter uppsägning
- ej avtalad rad
- avrundning inom 1 kr
- fall som ska till granskning: okänt index, fel motpart, olika valuta och faktura över en justeringsdag

**Blind korpus** (`corpus-invoices-blind/`): 10 par skrivna av en subagent utan tillgång till prompten, koden eller de andra korpusarna. Subagenten får facitformatet, indextabellen och grindreglerna.

**Utvärdering:** ett nytt skript, `scripts/evaluate_invoices.py`, byggt som `evaluate.py`. Det sparar råsvaren och har läget `--report-only`.

**Mått:**
- **Tysta fel:** grinden släpper igenom ett resultat som avviker från facit. Det gäller en missad avvikelse, en påhittad avvikelse och fel belopp med mer än 1 kr per rad.
- Exakt rätt belopp.
- Grindens precision och recall.
- Andel rena fakturor som granskas i onödan.

**Lyckat när:**
- 0 tysta fel i både den syntetiska och den blinda korpusen.
- Högst 50 % av de rena fakturorna granskas i onödan.
- CLI:t ger en rapport som går att visa för en kund.

## Concierge

1. 10–15 företag ur operatörens nätverk (handel, bygg, småföretag). Be att få se de senaste 5–10 leverantörsfakturorna med tillhörande avtal, avidentifierade. Fråga inte om de skulle köpa tjänsten.
2. Kör CLI:t. Notera per företag: antal bekräftade avvikelser, värde per år och operatörens tidsåtgång.
3. **Fortsätt** om minst 3 av 10 företag har en bekräftad avvikelse värd minst 10 000 kr/år, eller om minst 3 vill betala för löpande kontroll.
4. **Stoppa eller tänk om** om färre än 2 av 10 företag har en bekräftad avvikelse.

Målvärdena är startvärden, inte uppmätta data.

**Sekretess:** riktiga dokument läggs i `corpus-invoices-real/`, som är gitignorerad. Företagen informeras om att dokumenten läses via Anthropics API/CLI.

## Risker att pröva tidigt

- **Indexklausulernas variation.** Svenska avtal anger olika index (KPI, KPIF, AKI, entreprenadindex) och olika jämförelsemånader. Om de flesta riktiga avtal hamnar i granskning för att indexet saknas, behövs fler serier innan concierge-fasen blir effektiv.
- **Radkopplingen.** Om modellen ofta är osäker på kopplingen blir granskningsandelen för hög. Det syns i den syntetiska korpusen.
- **Fakturor utan period.** Många fakturor anger bara fakturadatum. Det skulle skicka dem till granskning och behöver mätas på riktiga fakturor.
