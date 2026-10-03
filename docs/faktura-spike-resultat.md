# Spike-resultat: faktura mot avtal

**Datum:** 2026-10-03
**Beslut:** **GO till concierge, med villkor.** Kontrollen gav 0 tysta fel i både den syntetiska och den blinda korpusen. Men i den blinda korpusen gick 3 av 4 rena fakturor till granskning, och målet var högst hälften. I concierge-fasen granskar operatören ändå varje resultat, så det kostar tid men leder inte i sig till fel besked. Villkoren står sist i dokumentet.

## Vad som testades

Kontrollen jämför en leverantörsfaktura med avtalet den är utställd under och letar efter tre fel:
- pris över avtalspriset
- prishöjning utöver indexklausulen
- fakturering utanför avtalsperioden

AI läser avtalets prisvillkor och fakturan i två nya `claude -p`-anrop och föreslår vilken avtalsrad varje fakturarad hör till. Ren Python-kod gör alla beräkningar. Den validerade deadlineprompten är orörd.

- **Syntetisk korpus** (`corpus-invoices/`): 7 avtal och 20 fakturor. Facit skrevs för hand innan någon AI kördes och räknades fram med `Decimal` direkt ur indextabellen, utan kontrollkoden. En oberoende granskare räknade om alla facit och fick samma belopp på öret.
- **Blind korpus** (`corpus-invoices-blind/`): 6 avtal och 10 fakturor, skrivna av en subagent som bara fick produktens regler, facitformatet och indextabellen. Den fick inte se prompterna, koden eller den syntetiska korpusen. En oberoende granskare kontrollerade facit före körningen, och inget ändrades.
- **Indexvärden:** riktiga KPI-värden (1980=100) från SCB:s öppna API, sparade med källa i `data/index/`.
- **Körningar:** en per korpus, med Opus via `claude -p`, totalt 34 + 22 anrop.

## Resultat

| Korpus | Tysta fel | Exakt utfall och belopp | Precision | Recall | Rena fakturor till granskning | Extraktionsfel |
|---|---|---|---|---|---|---|
| Syntetisk (20) | **0** | 11/12 | 8/9 | 8/8 | 1/5 | 0 |
| Blind (10) | **0** | 2/8 | 2/8 | 2/2 | **3/4** | 0 |

Ett tyst fel är ett resultat som grinden släpper igenom men som avviker från facit. Det gäller både en missad överdebitering och en falsk anklagelse.

Råsvaren ligger i `corpus-invoices/evaluation.json` och `corpus-invoices-blind/evaluation.json`. Kör `python scripts/evaluate_invoices.py [--corpus …] --report-only` för att räkna om dem utan nya anrop.

**Avvikelser som hittades med exakt belopp:**

| Fall | Belopp |
|---|---|
| Indexhöjning 6 % två år i rad | 4 135,73 kr |
| Taket på 3 % ignorerat | 1 258,38 kr |
| För högt timpris | 339,00 kr och 3 200,00 kr |
| Avgift i EUR | 150,00 EUR |
| Fakturering efter avtalets slut | 23 000,00 kr |
| Fakturering efter uppsägning | 2 443,75 kr |
| Indexhöjning tillämpad två gånger (blind) | 580,99 kr |

## Vad som stoppade de svåra fallen

| Fall | Risk | Vad som fångade det |
|---|---|---|
| Okänt index (Avfallsindex) | Fel tak | Serien blir `OTHER` och går till granskning |
| Period över en indexjustering | Halvt gammalt, halvt nytt pris | Koden ser att perioden spänner över justeringsdagen |
| KPI som inte publicerats än | Ett påhittat värde | Värdet saknas i tabellen och fallet går till granskning |
| 5 kr över tillåtet pris efter index | Falsk anklagelse vid avrundad indexförändring | Avrundningsbandet |
| Dagar fakturerade mot timpris | Falsk anklagelse på 16 100 kr | Prompten sätter osäker koppling vid annan enhet |
| Fel leverantör | Kontroll mot fel avtal | Organisationsnumret |
| Faktura i SEK, avtal i EUR | Jämförelse av olika valutor | Valutakontrollen, och modellen flaggade det själv |
| Fast höjning 3 % per år | Kan inte uttryckas som index | Prompten (tvetydighet) och grindens ordregel |
| "Senast publicerade KPI" (blind) | Gissad jämförelsemånad | Prompten svarar `null` och skickar fallet till granskning |
| Faktura efter tidsbestämd period med option (blind) | Falsk periodavvikelse | Periodkontrollen. `skotsel_2026q2` stoppades också av tvetydigheten kring taket, så optionsregeln prövades inte ensam |

## Avvikelser, lästa manuellt

**Syntetisk, 1 onödig granskning.** `stad_2023jun_extra_rad` innehåller en fönsterputsrad. Fakturamodellen ser bara avtalets prisrader och inte avtalets mening "Fönsterputs ingår inte". Den kunde därför inte utesluta att raden var "extra städning" och satte osäker koppling, precis som prompten säger.

**Blind, 6 onödiga granskningar:**
1. **Grindens ordregel slår till på uttryckliga negationer (3 fall).** "Timpriserna är fasta … och indexregleras inte" och "omfattas inte av indexreglering" matchar regeln som kräver en indexklausul när avtalet nämner index. Det är det största problemet, och en kodgranskare varnade för just detta.
2. **Fast basmånad kombinerad med tak mot föregående pris (2 fall).** Modellen frågar om ett år som taket begränsade får tas igen senare. Avtalet säger inte det. Facit tolkade taket mot föregående pris, men frågan är rimlig.
3. **Arbete utfört före fakturaperioden (1 fall).** En engångsrad avsåg arbete som avslutades innan perioden började. Prompten säger att rader med en annan period ska granskas, så modellen följde reglerna.

Ingen av dessa ändrades efter körningen, eftersom den blinda korpusen ska vara en ren mätpunkt.

## Ändringar under spiken

Kodgranskningen efter varje steg hittade vägar till tysta fel i den ursprungliga planen. Alla stängdes före korpuskörningarna. Besluten finns i specen.

- **Index:**
  - Klausuler som inte går ihop går till granskning: jämförelsemånad efter justeringen, basmånad som inte ligger före första jämförelsen, stegvis justering med motstridig basmånad, tak under golv, och första justering före avtalets start.
  - Avrundningsband: en överdebitering inom 0,05 % plus 1 kr per justering på en indexerad rad går till granskning, inte till anklagelse.
- **Fakturarader:**
  - Dubbeldebitering går till granskning, alltså flera rader mot samma fasta avgift.
  - Kreditrader, á-pris × antal som inte stämmer, antal som inte passar perioden och osäkra kopplingar går också till granskning.
  - För fakturor helt utanför avtalsperioden körs samma kontroller per rad, och rader utanför avtalet räknas inte med i beloppet.
- **Grinden stoppar även när:**
  - ingen rad kunde jämföras
  - citatet är trivialt eller beloppet inte står i sitt citat
  - avtalet nämner index men ingen klausul lästes ut
  - fakturadatum ligger mer än ett år från perioden
  - startåret eller första justeringsåret inte står i avtalet
  - leverantören inte är avtalets motpart
- **Prompterna:**
  - Båda skrevs om efter två granskningsrundor. Ett överpris är aldrig skäl att markera raden som "ej avtalad".
  - Perioder som "mars 2026" räknas om till datum.
  - Följande går till tvetydigheter: kreditfakturor, priser inklusive moms, priser per användare och månad, delvis indexering, trappade priser, fasta höjningar, jämförelsemånad utan namngiven månad och första justering utan år.
- **Indexdata:** SCB bytte basår till 2020=100 från 2026. Tabellen med 1980=100 uppdateras inte efter 2025-12. Serien fortsätter därför med SCB:s ombasade värden (`KPI2020M1980`) från 2026-01.
- **Robusthet:** trasiga svar från `claude -p` ger nu `ExtractionError` i stället för en krasch. Det gäller även mejlboten.

Den syntetiska korpusen styrde inga promptändringar. Den skrevs efter granskningarna men före körningen och användes bara som mätning. Den blinda korpusen har inte heller styrt något.

## Uppföljning: negationer i ordregeln (blind korpus 2)

Ordregeln för index släpper nu igenom en indexterm som står direkt ihop med en negation, till exempel "indexregleras inte" eller "not subject to CPI". Mellan negationen och termen får bara en kort lista ofarliga ord stå. Förbehåll som "inte oftare än", "inte före 2027" och "under det första året" räknas fortfarande som omnämnanden.

Ändringen mättes på en ny blind korpus (`corpus-invoices-blind-2/`). Den hade 6 avtal och 10 fakturor och skrevs utan tillgång till koden eller den första blinda korpusen. Tre avtal har fasta priser. Facit kontrollerades oberoende och committades före körningen.

| Korpus | Tysta fel | Exakt utfall och belopp | Precision | Recall | Rena fakturor till granskning |
|---|---|---|---|---|---|
| Blind 2 (10) | **0** | 5/8 | 2/5 | 2/2 | 2/3 |

Alla fem avvikelser som facit pekade ut hittades med exakt belopp. Dit hör ett tak på 4 % som ignorerats, fel KPI-månad, KPI-påslag på ett fastprisavtal, fakturering efter avtalets slut och ett pris som ett tilläggsavtal hade sänkt.

**Ordregeln stoppade fortfarande alla tre fastprisfakturor.** Den nya negationsregeln fångade ingen av formuleringarna:
- "Någon uppräkning enligt KPI eller något annat index görs inte": negationen står långt från "KPI".
- "will not be adjusted for inflation or by reference to any index": för många ord står mellan negationen och termen.
- Samma avtal som i första punkten säger också att indexreglering får förhandlas inför en förlängning. Ett ordmönster kan inte skilja det från en riktig indexklausul.

Två av de tre fakturorna hade ändå gått till granskning av andra skäl. Den ena hade en otydlig fakturarad, den andra en tvetydighet som modellen själv flaggade om priserna under förlängningen.

**Slutsats:** ett ordmönster räcker inte för att avgöra att ett avtal saknar indexering. Ett bättre angreppssätt följer samma princip som resten av produkten:
- Prismodellen citerar meningen som säger att priserna är fasta.
- Grinden kontrollerar att citatet står ordagrant i avtalet och innehåller en negation.
- Alla andra indexomnämnanden i avtalet går fortfarande till granskning.

Regeln har inte justerats efter den här körningen.

## Förbehåll

- **Inga riktiga fakturor är testade.** Båda korpusarna är syntetiska.
- **En körning per korpus.** Variation mellan körningar är inte mätt.
- **Bara KPI stöds.** Andra index går alltid till granskning.
- **Samma modelltyp.** Subagenten som skrev den blinda korpusen är samma typ av modell som den som läser dokumenten.
- **Grindens ordregler är heuristiker.** Exempel är "index" i texten, startåret i texten och beloppet i citatet. De felar åt det försiktiga hållet, men de kostar onödiga granskningar. Den blinda körningen visar det.
- **Fakturamodellen ser bara avtalets prisrader** med citat, inte hela avtalet. Undantag i andra klausuler syns inte för den.
- **Fakturakontrollen ärver varje tvetydighet från deadlineextraktionen.** En konflikt i uppsägningstiden, till exempel, skickar varje faktura under det avtalet till granskning även när priserna är tydliga.
- **API-vägen är inte provad.** Allt körs via `claude -p` på abonnemanget.

## Villkor och nästa steg

1. **Ordregeln för index ska förstå negationer.** Det var hälften av de onödiga granskningarna i den första blinda korpusen.
   - Gjort: en smal negationsregel, mätt på blind korpus 2. Den räckte inte för formuleringarna där (se uppföljningen ovan).
   - Kvar: ersätt ordmönstret med ett citat från prismodellen som grinden verifierar. Mät det på riktiga dokument, inte på någon av de blinda korpusarna.
2. **Concierge:** kör CLI:t på 5–10 leverantörsfakturor med avtal från 10–15 företag i ditt nätverk. Använd `python -m contract_tracker.invoices check --contract … --invoice … [--terminated-per …] --sender-address "<kundens adress>" --sender-signature "<kundens namn>"`. Notera per företag:
   - antal bekräftade avvikelser
   - värde per år
   - din tidsåtgång, inklusive granskningarna
   
   Lägg dokumenten i `corpus-invoices-real/`, som är gitignorerad.
3. **Fortsätt** om minst 3 av 10 företag har en bekräftad avvikelse värd minst 10 000 kr/år, eller om minst 3 vill betala för löpande kontroll. **Stoppa eller tänk om** om färre än 2 av 10 har något att hämta.
4. **Mät på riktiga dokument** två kända orsaker till granskning:
   - avtal som bara säger "årligen den 1 januari", utan år för första justeringen
   - avtal där bara vissa rader indexeras
   
   Båda skickar alla fakturor under avtalet till granskning. Möjliga åtgärder är ett fält för återkommande justeringsmånad och ett fält per prisrad för om den indexeras.
5. **Fakturamodellen kan få avtalets undantag** ("ingår inte") som extra kontext, om onödiga granskningar för "ej avtalade" rader visar sig vanliga.
