# Spike-resultat: avtalsextraktion + datummotor

**Datum:** 2026-10-01
**Beslut:** **GO**, med villkoren under "Krav för nästa delprojekt". Spiken visar att kedjan AI-extraktion → granskningsgrind → datummotor fungerar på våra egna kantfall. Den visar inte att kedjan klarar riktiga avtal.

## Vad som testades

Tolv syntetiska avtal (`corpus/`): elva svenska och ett engelskt. Facit skrevs för hand innan någon AI kördes. Varje avtal extraherades tre gånger med Opus via `claude -p --json-schema`, totalt 36 körningar. Därefter gick resultatet genom granskningsgrinden och datummotorn med referensdatum 2026-10-01.

Huvudmåttet var **tysta fel**: grinden släpper igenom avtalet men deadline är fel. Ett avtal som enligt facit ska till granskning räknas som tyst fel om grinden säger ok.

## Resultat

| Mått | Resultat |
|---|---|
| **Tysta fel** | **0 / 36** |
| Exakt rätt deadline | 30 / 30 |
| Rätt värde per fält (alla sju fälten) | 36 / 36 vardera |
| Grindens recall | 6 / 6 |
| Grindens precision | 6 / 9 |
| Variation mellan körningarna | Ingen i fälten, ±0,05 i säkerhet |

Råsvaren ligger i `results/evaluation.json`. Kör `python scripts/evaluate.py --report-only` för att få rapporten utan nya anrop.

## Vad som skyddade i de svåra fallen

| Avtal | Risk | Vad som fångade det |
|---|---|---|
| 08 motstridig uppsägningstid | Modellen väljer §5 (3 mån) och citerar den ordagrant. Citatkontrollen släpper då igenom avtalet. | Promptregeln "motstridigt värde → null" plus säkerhet 0,70–0,75. Utan promptregeln hade bara säkerheten skyddat. |
| 09 uppsägningstid saknas | Hävningsklausulens 30 dagar tolkas som uppsägningstid. | Schemadefinitionen (bara uppsägning vid periodens slut) plus strukturkontrollen (förlängning utan uppsägningstid). Säkerheten var **exakt 0,85** och hade klarat tröskeln. |
| 10 tilläggsavtal | Den gamla uppsägningstiden används. | Promptregeln "tilläggsavtal går före". Rätt i 3/3. |
| 03 förtida avbrytande | Varselklausulen tolkas som förlängningsvillkor. | Rätt i 3/3, men säkerheten var bara 0,87–0,90. |

Slutsats: **modellens egen säkerhet räcker inte som skydd.** Det som gjorde jobbet var strukturkontrollerna och promptreglerna. Säkerheten fungerade som ett andra lager för avtal 08, men låg på gränsen för avtal 09.

## Avvikelser, lästa manuellt

- **Avtal 12 ("tills vidare, uppsägning vid varje avtalsårs utgång")** gick till granskning i alla tre körningarna, trots att alla fält var rätt. Säkerheten låg på 0,6–0,7. Det är de tre falsklarmen bakom precisionen 6 av 9. Det kostar en manuell granskning men ger aldrig fel datum.
- **KPI-indexeringen** i avtal 07 hittades i alla körningar med rätt datum. Inga påhittade åtaganden förekom i de andra avtalen. Beskrivningarna skrevs dock **på engelska** trots svenska avtal.

## Förbehåll

1. **Syntetiska avtal.** Vi skrev både avtalen och facit, så resultatet gäller bara de kantfall vi själva tänkte på.
2. **Prompten skrevs med kännedom om korpusen.** Reglerna om motstridiga klausuler och om hävning formulerades allmänt, men korpusen var känd när de skrevs. En testmängd som ingen sett i förväg saknas.
3. **Bara textfiler.** PDF-läsningen via `pypdf` är inte testad mot riktiga PDF:er. Inskannade avtal utan textlager stöds inte alls.
4. **Kalenderimporten** av `.ics` är kontrollerad på filnivå (heldagshändelser, `DTSTART;VALUE=DATE`) men inte importerad i Kalender.app.

## Krav för nästa delprojekt

1. **Validering mot riktiga avtal innan någon kund kopplas på.** 20–30 avidentifierade avtal, varav några PDF:er och några inskannade. Facit ska skrivas av någon som inte har sett prompten.
2. **Rullande deadlines.** Motorn räknar i dag bara fram den första avtalsperioden och den första förlängningen. Grinden flaggar en passerad deadline. Ett avtal som redan har förlängts ska i stället få nästa kommande deadline.
3. **Ett uttryckligt fält för tvetydigheter i schemat**, till exempel `ambiguities: list[str]`. Då kan modellen peka ut motstridiga klausuler direkt, i stället för att det bara syns som `null` plus låg säkerhet.
4. **Säkerhetströskeln behöver kalibreras på riktiga avtal**, eller tas bort som grind. Den gav falsklarm på avtal 12 och låg på gränsen för avtal 09.
5. **Ekonomiska åtaganden beskrivs på kundens språk.**
6. **Produktion via API, inte `claude -p`.** `extract_terms` byts mot `client.messages.parse()` med API-nyckel. En SaaS får inte köras på ett personligt abonnemang.
7. **Vår part per kund.** I dag skickas vårt företagsnamn som argument. I produktion ska det komma från kundens organisationsuppgifter, gärna organisationsnummer.
8. **Kalender-UID per avtal.** Dagens UID härleds från händelsens innehåll. Om ett avtal ändras ligger den gamla händelsen kvar. Med avtals-ID i UID kan händelser uppdateras och tas bort.
9. **Öppen fråga: helgdagar.** En deadline som infaller på en lördag eller söndag flyttas inte i dag. Försiktigast vore att flytta den till föregående vardag. Det behöver beslutas.

## Uppföljning 2026-10-01: krav 2 och 3 genomförda

- **Rullande deadlines (krav 2).** `calendar_events(terms, today)` hoppar fram till den första perioden vars deadline inte har passerat, och ger den perioden och nästa. Grinden flaggar inte längre en passerad deadline för avtal som förlängs automatiskt, utan bara för tidsbestämda avtal som redan har löpt ut.
- **Fältet `ambiguities` (krav 3).** Om listan inte är tom går avtalet till granskning, med modellens förklaring som skäl.

Kontrollkörning, 1 × 12 avtal: **0 tysta fel**, 10/10 exakt rätt deadline och 12/12 rätt värde i varje fält. Modellen rapporterade tvetydigheter **bara** i avtal 08, 09 och 12, och inga i de nio rena avtalen.

- **Avtal 09 har nu två oberoende skydd.** Modellen förklarar att 30 dagar i hävningsklausulen är en rättelsefrist och inte en uppsägningstid. Tidigare fångades avtalet bara av strukturkontrollen.
- **Avtal 08** pekar ut §5 mot Bilaga 2. Modellen noterar dessutom att Bilaga 1 saknas i texten.
- **Avtal 12** går fortfarande till granskning, men nu med en begriplig motivering: "tills vidare" har tolkats som 12 + 12 månader. Den som granskar ser alltså vilken tolkning som gjorts, inte bara en låg säkerhet.

Råsvaren från tre körningar med det tidigare schemat finns i git-historiken (commit 3cecb5a). `results/evaluation.json` innehåller nu kontrollkörningen.

## Uppföljning 2026-10-01: helgregeln (krav 9) beslutad och genomförd

**Beslut:** en uppsägningsdeadline som infaller på en ledig dag flyttas till föregående vardag. Lediga dagar är lördag, söndag, svenska helgdagar samt midsommar-, jul- och nyårsafton. Kalendern kommer från paketet `holidays`, med kategorierna `PUBLIC` och `DE_FACTO`. Flytten sker bara bakåt, eftersom tvivelsfall ger det tidigare datumet. Varningen räknas från det flyttade datumet. Slutdatum för tidsbestämda avtal flyttas inte, eftersom de inte kräver någon åtgärd.

Facit ändrades för fem avtal: 01 (lördag), 04 (Kristi himmelsfärdsdag), 05 och 06 (söndag) och 07 (långfredagen till skärtorsdag). De sparade svaren räknades om med `evaluate.py --report-only` utan nya anrop. Resultatet blev 0 tysta fel och 10/10 exakt rätt deadline.

## Uppföljning 2026-10-01: förlängningsoptioner

Det första riktiga avtalet vi läste, ett offentligt ramavtal (avtal E), visade ett glapp: köparen fick förlänga ett år, men bara om det meddelades senast sex månader före avtalets slut. Schemat kunde inte uttrycka det. Ett ok med bara slutdatum hade missat den enda dag som krävde en åtgärd.

- **Schemat:** fältet `extension_option` beskriver vem som har optionen (`us`, `counterparty` eller `both`), förlängningens längd och sista dag att meddela, uttryckt som en uppsägningsperiod. En option kan inte kombineras med automatisk förlängning. Utan angiven tid för meddelandet går avtalet till granskning.
- **Motorn:** ger en varning, sista dagen att utnyttja optionen (flyttad till närmast föregående vardag) och slutdatum. Optioner rullas inte vidare. När sista dagen har passerat vet vi inte om optionen användes, och grinden skickar avtalet till granskning.
- **Korpusen:** nytt syntetiskt avtal 13, ett ramavtal med option 1+1 år.

Kontrollkörning, 1 × 13 avtal: **0 tysta fel**, 11/11 exakt rätt deadline och 13/13 rätt värde i varje fält, även `extension_option`. Modellen hittade inga optioner i de tolv avtal som saknar dem.

## Uppföljning 2026-10-01: tills vidare-avtal

Avtal A:s §3.1 ("continue unless and until terminated") och vanliga svenska formuleringar som "gäller tills vidare med tre månaders ömsesidig uppsägning" har ingen periodgräns. Det finns alltså inget datum att bevaka.

- **Schemat:** fältet `open_ended` anger om avtalet kan sägas upp vilken dag som helst, eventuellt efter en bindningstid i `initial_term_months`. Ett avtal som löper tills vidare kan inte samtidigt förlängas automatiskt eller ha en förlängningsoption. Ett avtal som inte löper tills vidare måste ha en avtalstid.
- **Motorn:** ett rent tills vidare-avtal ger inga händelser. Med bindningstid ges en deadline före bindningstidens slut. När den har passerat finns inget kvar att bevaka.
- **Korpusen:** två nya syntetiska avtal, 14 (rent tills vidare) och 15 (bindningstid 12 månader, därefter tills vidare).

Kontrollkörning, 1 × 15 avtal: **0 tysta fel**, 12/12 exakt rätt deadline, 15/15 rätt värde i varje fält, grindens precision 2/2 och recall 2/2.

**Förbehåll:** avtal 12 ("uppsägning vid varje avtalsårs utgång") gick tidigare till granskning i onödan, men gick nu igenom med säkerheten 0,85, exakt på tröskeln. Promptregeln som skiljer tills vidare-avtal från avtal som bara kan sägas upp vid periodslut beskriver just den typen av avtal. Förbättringen kan alltså bero på att regeln är anpassad till korpusen. Det måste prövas mot riktiga avtal. Den största risken är att ett avtal med periodslut felaktigt tolkas som tills vidare. Det ger ett tyst fel, eftersom avtalet då inte får någon deadline alls.

## Uppföljning 2026-10-01: kalender-UID per avtal (krav 8)

UID:t bygger nu på avtals-ID, typ av händelse och periodnummer räknat från startdatumet (0 = första avtalsperioden). Datum och rubrik ingår inte. Om ett tilläggsavtal ändrar uppsägningstiden får händelsen alltså samma UID och kan uppdateras. När deadlines rullar vidare får varje period en egen händelse. I CLI:t anges avtals-ID med `--contract-id`, och standard är filnamnet. I produktionen ska det komma från databasen eller från e-signeringstjänstens dokument-ID.

Kvar till kalenderdelprojektet:
- **Uppdatering kräver ett högre `SEQUENCE`-värde** för att alla kalenderklienter ska ta emot den. Det förutsätter att vi sparar vilken version som senast skickades.
- **Borttagna händelser.** Om ett avtal ändras så att en händelse försvinner, till exempel när det blir ett tills vidare-avtal, måste den gamla händelsen tas bort uttryckligen.
- **Microsoft Graph och Google Calendar** använder egna händelse-ID:n. Vi behöver spara kopplingen från (avtal, typ, period) till leverantörens ID.

## Uppföljning 2026-10-01: blind testmängd

För att pröva om reglerna var anpassade till vår egen korpus fick en separat subagent skriva 10 nya avtal med facit i `corpus-blind/`: 9 svenska och 1 engelskt. Subagenten fick bara facitformatet och datumkonventionerna. Den fick inte läsa prompten, källkoden eller de andra korpusarna. Jag kontrollerade facit mot datummotorn och klausulerna och ändrade ingenting.

Avtalen innehöll situationer vi inte själva hade skrivit: uppsägningstid lika lång som förlängningsperioden (1 år), första deadline redan passerad med rullning till en söndag, deadline på julafton, ett leasingavtal med startdatum i en bilaga och förtida uppsägning som distraktor, en option 2 × 6 månader med 60 dagars varsel, förlängning med 24 månader, tills vidare med minimitid som slutar på skottdagen, Go-Live Date i en Order Form, motsägelse mellan huvudavtal och bilaga, ett startdatum som beror på ett leverantörsbyte samt ett tilläggsavtal med oklar startpunkt.

Resultat, 1 × 10 avtal: **0 tysta fel**, 7/7 exakt rätt deadline, grindens precision 3/3 och recall 3/3. Fälten var rätt i 88 av 90 fall. De två avvikelserna gällde avtal 10, där modellen valde en tolkning men själv flaggade oklarheten, så avtalet gick till granskning.

**Förbehåll:** subagenten är samma typ av modell som den som läser avtalen. Testet fångar regler som vi har anpassat till vår egen korpus, men inte svagheter som modellerna har gemensamt. Det ersätter inte riktiga avtal.

## Uppföljning 2026-10-01: avsändarens part, tvetydigheter och anteckningar (mejldemon)

Mejldemon ändrade prompten på tre sätt. Vår part avgörs nu från avsändarens adress, namn och mejltext. Fria textfält skrivs på svenska. Ett nytt fält, `notes`, rymmer anteckningar som inte leder till granskning.

- **Fältet `notes`.** När tvetydigheterna började visas för kunden på svenska använde modellen `ambiguities` för förklaringar av tydliga klausuler. Två rena avtal i den blinda korpusen gick då till granskning i onödan. Ett eget fält för anteckningar löste det. Men i den första versionen flyttade modellen en verklig oklarhet till anteckningarna (blind 10), och den fångades bara av säkerhetströskeln.
- **Gränsdragning.** En tvetydighet är ett datum som avtalet självt lämnar öppet, motsägelsefullt eller knutet till en händelse utan angivet datum. En anteckning, högst tre, är ett datum som står i avtalet men som en senare händelse kan ändra.
- **Resultat, 1 × 16 syntetiska + 1 × 10 blinda avtal:** 0 tysta fel, 19/19 exakt rätt deadline, grindens precision och recall 3/3 i båda korpusarna. 23 av 26 avtal har inga anteckningar.
- **Förbehåll:** den blinda korpusen har nu styrt två ändringar i prompten och är inte längre blind. En ny blind uppsättning bör skrivas innan demon visas för presumtiva kunder.

## Uppföljning 2026-10-01: ny blind korpus (`corpus-blind-2/`)

En ny subagent, som inte fick läsa prompten, koden eller de andra korpusarna, skrev 10 avtal: 9 på svenska och 1 på engelska. Jag kontrollerade facit mot datummotorn och klausulerna och ändrade ingenting. Prompten justerades inte efter körningen. Resultatet är alltså en ren mätpunkt.

Resultat, 1 × 10: **0 tysta fel**, recall 3/3, men **precision 3/6**. Exakt rätt deadline i 6/7 fall, där det sjunde gick till granskning.

De tre onödiga granskningarna:
1. **Härlett startdatum** ("första dagen i månaden efter godkänd leverans", där leveransen var 19 augusti). Modellen räknar enligt regel aldrig ut datum själv, så fältet blev `null`.
2. **Uppsägningstid i veckor.** Modellen räknade rätt till 84 dagar men flaggade ändå veckorna som oklarhet.
3. **Prisvillkor** flaggades som tvetydighet, trots att regeln säger att tvetydigheter bara gäller datum.

Klarades: option som motparten har, tilläggsavtal som bara ändrar en klausul, avsändare från motpartens sida (bostadsrättsförening), deadline på nyårsafton som flyttas och rullning till nästa period.

## Uppföljning 2026-10-01: riktiga avtal och samlad promptomgång

**Riktiga avtal, före ändringen** (`corpus-real/`, gitignorerad, 5 avtal: avtal A (MSA) och avtal B (NDA), avtal C (transport), avtal D (nyttjanderätt), avtal E (betalkort)): **0 tysta fel**, 3/3 exakt rätt deadline, recall 2/2, precision 2/4. Två fel i facit rättades (motpartens namn i NDA:n står bara i filnamnet; "Limited" mot "Ltd"). Avtal C och avtal D gick till granskning för uppsägning i förtid vid en händelse, tomma underskriftsfält och bilagor som saknas.

**Ändringar i prompten:**
- En tvetydighet gäller bara villkoren som deadlines räknas fram från (startdatum, avtalstid, förlängning, uppsägningstid, option) eller att avsändarens part inte kan avgöras.
- Uttryckligen inte tvetydigheter, utan högst anteckningar: förtida uppsägning vid en händelse, tomma underskriftsfält när avtalsperioden har datum, bilagor som saknas (utom när uppsägningstiden bara står där), pris och indexering, ej ifyllda partsnamn.
- Veckor räknas om till dagar. Omräkningen är inte en tvetydighet.
- Ett startdatum knutet till en händelse vars datum står i avtalet är startdatumet. Ett startdatum som måste räknas fram från ett händelsedatum ger `null` och granskning (beslut: hellre granskning än risk för tyst fel).
- Det som läggs i anteckningar ska inte sänka säkerheten.

Den första versionen av startdatumsregeln ("även när händelsens datum står i avtalet") var för bred och skickade tre korrekta avtal i blind 1 till granskning. Den snävades in till regeln ovan.

**Resultat efter ändringen, 1 körning per avtal:**

| Korpus | Tysta fel | Exakt deadline | Precision | Recall |
|---|---|---|---|---|
| Syntetisk (16) | 0 | 12/12 | 3/3 | 3/3 |
| Blind 1 (10) | 0 | 7/7 | 3/3 | 3/3 |
| Blind 2 (10) | 0 | 6/7 | 3/4 | 3/3 |

Den enda onödiga granskningen i blind 2 är fordonsleasingen med framräknat startdatum, alltså avsiktligt. Telekomavtalet (veckor) och konsultavtalet (prisvillkor) går nu igenom. Blind 2 har därmed styrt ändringar och är inte längre blind. De riktiga avtalen ska köras om efter ändringen.

**Riktiga avtal efter ändringen:** **0 tysta fel**, 3/3 exakt rätt deadline, **precision 2/2**, recall 2/2. Avtal C och avtal D går nu igenom grinden med säkerhet 0,88 respektive 0,85, och förtida uppsägning, saknade bilagor och förhandlingsklausulen hamnar i anteckningar. Avtal A (MSA) (startdatum saknas, §3.1 mot §3.2) och avtal B (NDA) (ingen avtalstid) går fortfarande till granskning. De tre fältavvikelserna gäller alla avtal A (MSA), som granskas ändå: 11 månader och `open_ended=false` där facit har `null`, samt "Ltd" mot "Limited" (båda formerna står i avtalet).

## Mejldemo 2026-10-01: provet från början till slut

Boten kör under launchd på ett plusalias av ett befintligt Gmail-konto (se specen). Tre mejl skickades från en tillåten adress till aliaset:

1. **Avtal 01** som bilaga: godkänt i grinden, sammanfattning och två inbjudningar (29 september 2028 och 28 september 2029).
2. **Avtal 08** som bilaga: granskningssvar som förklarar att § 5 och Bilaga 2 anger olika uppsägningstider, med dold kopia till operatören. `approve ct-3 --set notice_period=6 månader` skickade sammanfattning och två inbjudningar.
3. **PDF utan textlager:** svaret "Vi kunde inte läsa avtalet".

Inbjudningarna visas med OSA-knapp och rätt heldag i Outlook (se specen).

**Fel som provet hittade:** launchd-boten och en manuell `once` hämtade samma mejl samtidigt, och varje mejl besvarades två gånger. Ett lås på databasen (`run_once` tar `fcntl.flock` på `<databas>.lock`) gör nu att körningarna turas om. Ett test med två parallella bottar återskapade felet innan rättningen.

**Omstart:** efter omstart av datorn startade boten av sig själv inom två minuter (`launchctl list` visar ett process-id) med en tom fellogg.

**Kvar inför demor för andra:** en egen avsändaradress på egen domän (till exempel ett alias i Google Workspace), så att raden "<konto> Åt <alias>" försvinner. API-vägen (`extractor = "api"`) är inte validerad med en riktig nyckel.

## Uppföljning 2026-10-01: blind korpus 3 (`corpus-blind-3/`)

En ny subagent skrev 10 avtal (9 svenska, 1 engelskt) med facit, utan tillgång till prompten, koden eller tidigare korpusar. Den fick facitformatet, datumkonventionerna och produktens granskningsregel (som facit måste följa). Facit kontrollerades mot datummotorn (7/7) och ändrades inte. Prompten justerades inte efter körningen.

Avtalen innehöll bland annat: rullning förbi en passerad frist till nyårsafton, 90 dagars uppsägning (inte 3 månader), olika uppsägningstid för parterna i ett tills vidare-avtal, orderformulär med företräde framför MSA och kunden som avsändare, ett tilläggsavtal som ersätter avtalstidsklausulen, en option som motparten innehar med operatören som avsändare, startdatum som räknas från en slutbesiktning utan datum, motstridig uppsägningstid mellan huvudavtal och bilaga, samt en optionsfrist som redan passerat.

Resultat, 1 × 10: **0 tysta fel**, 7/7 exakt rätt deadline, **grindens precision 3/3 och recall 3/3**, alla fält 90/90.

**Förbehåll:** en körning per avtal, och subagenten är samma typ av modell som den som läser avtalen. Korpusen har inte styrt någon ändring och kan användas som ren kontrollmängd tills den gör det.
