# Design: startsidan som dokumentdemonstration

**Datum:** 2026-10-07
**Ersätter:** startsidan och 3D-heron från webbplatsspecen (`2026-10-06-forwardly-webbplats-design.md`, steg 1). Identiteten "Ink & highlighter", menyn, tjänstesidorna och textsidorna ligger kvar.
**Prototyper (gitignorerade):**
- `.superpowers/brainstorm/21712-1791327617/content/signature-sequence-v3.html`: signatursekvensen, godkänd.
- `.superpowers/brainstorm/21712-1791327617/content/home-v2-a4.html`: sidans ordning och sektioner, godkänd.

Alla värden som behövs står i den här specen.

## Bakgrund

Den byggda startsidan känns "väldigt vit" och "väldigt tom". Den består av en 3D-scen som är 520vh lång och visar papper med streck i stället för text, följd av två korta sektioner på samma beige bakgrund.

Ägaren vill att besökaren ska följa ett dokument från ett otydligt avtal till ett tydligt beslut. Animationen blir då en demonstration av tjänsten och inte dekoration.

## Beslut

| Fråga | Beslut |
|---|---|
| Riktning | Sidan ska kännas som en digital granskningsbyrå: precis, trovärdig och med dokumenten i centrum. |
| Signatur | Ett avtal kommer i fokus. En riktig, läsbar klausul stryks över, och markeringen blir ett datum. Källan och resultatet binds ihop av en synlig linje. |
| Teknik | HTML och CSS med perspektiv, lager och skuggor, styrt av scroll. three.js och React Three Fiber tas bort. |
| Färger | Papper, bläckblått och svart bläck. Gult används bara som överstrykning på ord, rader och belopp, aldrig som bakgrund. Bläckblått är den enda stora färgytan och förekommer en gång. |
| Huvudbudskap | Rubrik och CTA syns direkt, innan något scrollas. |
| Rörelse | En större scrollsekvens. Efter den kommer vanlig scroll med små övergångar. |
| Rytm | Varje sektion bär en idé. Kompositionen växlar mellan tvåspalt, brett dokument och korta fakta. |

## Sidans ordning

| # | Sektion | Vad besökaren ska förstå |
|---|---|---|
| 1 | Hero och signatursekvens | Vad tjänsten gör, visat på ett riktigt avtal |
| 2 | Avtal och faktura möts | Hur en felaktig faktura upptäcks |
| 3 | Fotoband | Vem tjänsten är för (värme, människor) |
| 4 | Exempelrapport (`#example`) | Vad man får tillbaka, och vad granskningen tillför |
| 5 | Förtroende (bläckblå) | Varför man kan lita på svaret |
| 6 | Pilotvillkor | Vad det kostar och vad som händer med dokumenten |
| 7 | Avslutning | Hur man börjar |

## 1. Hero och signatursekvens

### Copy

- **Rubrik (h1):** "Know what you owe. *And when to act.*" Kursiven har färgen `seal`.
- **Ingress:** "We check contract deadlines and invoice prices against what you signed, with the source clause attached."
- **Knappar:**
  - "Request a free check" (primär) → `/free-check`
  - "See an example" (sekundär, kantlinje) → `#example`

### Avtalet i scenen

Dokumentet är HTML med riktig text i Newsreader 15px/1,62, och är 480px brett. Paragrafnumren står i Geist Mono 11,5px i vänstermarginalen.

> **Service Agreement**
> Northwind Facilities AB · signed Dec 2025 · page 2 of 5
>
> **§3 Invoicing.** The Supplier invoices the monthly fee in advance. Invoices are payable within 30 days.
> **§4 Term and termination**
> **4.1** The agreement enters into force when signed by both parties.
> **4.2** The agreement runs for *three years from 1 January 2026*. The agreement renews for 12 months at a time unless terminated *three months before the end of the term*.
> **4.3** Either party may terminate the agreement with immediate effect if the other party materially breaches it.
> **§5 Liability.** Each party's liability is limited to the fees paid in the twelve months before the claim.

Fraserna i kursiv är de som lyfts ur texten. 4.3 är en avsiktlig fälla: en hävningsklausul som inte är uppsägningstiden och därför inte markeras.

Bakom avtalet ligger två papper ("Invoice 4471" och "Customer Agreement") som glider isär och tonas bort när avtalet kommer i fokus.

### Steg och bildtexter

Bildtexterna ligger centrerat överst på scenen och har en räknare i Geist Mono ("01 / 04"). Till höger finns en stegskena med fyra markeringar, som i dag.

| Steg | Rubrik | Text |
|---|---|---|
| 01 | A contract, as it is. | Forward it by email. No login, no new tool. |
| 02 | We find the clause *that matters.* | Quoted word for word. The early-termination clause is not the one. |
| 03 | Software works out *the date.* | Three months back from the end of the term. Weekends move to the working day before. |
| 04 | You get *the day to act.* | In your calendar, with the clause it came from. Följs av knappen "Request a free check", som döljs när skärmen är för kort (se Koreografi). |

### Koreografi

Koreografin gäller den animerade versionen (se "När den statiska versionen visas"). Spåret är 340vh på bred skärm och 300vh på smal, med en scen som sitter fast (`position: sticky` under den 72px höga headern, höjd `100svh − 72px`). Scrollen ger ett värde `p` mellan 0 och 1. Det utjämnas med faktorn 0,12 per bildruta. Alla övergångar använder `easeInOutCubic`.

| p | Händelse |
|---|---|
| 0 | Hero-texten till vänster. Avtalet till höger, lutat: `rotateX(24°) rotateZ(-5°)`, `translateZ(-70px)`, skala 0,8, förskjutet 0,2 × bredden åt höger. |
| 0,015–0,09 | Hero-texten tonas ut och glider 40px uppåt. |
| 0,04–0,24 | Avtalet rätar upp sig, centreras och får skala 1. Skuggan blir djupare. |
| 0,08–0,30 | Papperen bakom glider isär. De tonas ut mellan 0,16 och 0,30. |
| 0,29–0,36 | Första meningen i 4.2 stryks över, från vänster till höger. |
| 0,35–0,45 | Andra meningen stryks över. |
| 0,30–0,42 | Övriga stycken dimmas till 68 % opacitet (WCAG AA för brödtext). Marginalnumret 4.2 byts mot ett blått märke "§4.2". |
| 0,47–0,58 | Avtalet glider åt vänster (−0,23 × bredden) och får skala 0,84. |
| 0,52–0,61 | Frasen "three years from 1 January 2026" lyfter ur texten och flyger till tidslinjen. Texten tonas bort under flygningen. |
| 0,60–0,67 | Tidslinjens axel ritas från vänster. Frasen har landat på axeln och tonas ut medan axeln ritas, i stället för att försvinna. Årtal och startpunkten "1 Jan 2026" visas. |
| 0,64–0,67 | Slutpunkten "Term ends · 31 Dec 2028" visas. |
| 0,64–0,735 | Frasen "three months before the end of the term" flyger till tidslinjen och blir det gula uppsägningsfältet (30 Sep–31 Dec 2028). |
| 0,73–0,76 | Uppsägningsfältet visas med full bredd direkt, utan växt från 40 % till 100 %. Frasen tonas ut över fältet. |
| 0,75–0,80 | En blå nål växer upp vid 29 Sep 2028. Etikett: "Last day to give notice · Fri 29 Sep 2028". |
| 0,79–0,83 | Not: "30 Sep 2028 is a Saturday, so the last day moves to Friday." |
| 0,81–0,89 | Kalenderposten växer fram under tidslinjen (26px uppåt, skala 0,94 → 1). |
| 0,87–0,96 | En blå linje (1,5px, med en prick i varje ände) ritas från markeringen i avtalet till källcitatet i kalenderposten. |

De flygande fraserna lyfter från frasens första rad, i samma textstorlek som avtalet, och växer till full storlek under flygningen.

På bred skärm anpassas avtalet efter skärmhöjden. `wideDocumentFit` skalar ner det och flyttar det nedåt så att det ryms mellan bildtexten och scenens nederkant. Skalan är aldrig under 0,5. Knappen "Request a free check" i steg 04 döljs när skärmen är för kort: under 800px höjd, eller under 960px höjd när bredden är under 1300px. "Free check" i menyn finns kvar. Knappen går att nå med tangentbordet så länge den syns.

Bildtexternas fönster: steg 01 0,10–0,27, steg 02 0,27–0,47, steg 03 0,47–0,78, steg 04 från 0,78 till slutet. Varje övergång tonas över 0,025.

Tidslinjen går från 1 dec 2025 till 31 mars 2029 och har årtalen 2026–2029.

Kalenderposten innehåller:
- datummärket "SEP 29"
- "Last day to give notice"
- "Fri 29 Sep 2028 · Service Agreement · Northwind"
- källraden "Source · §4.2 Term and termination" med citatet av den andra meningen och en gul vänsterkant

### Linjens väg

- **Bred:** linjen går vågrätt från slutet av ordet "term" och böjer sedan ner till citatet.
- **Smal och statisk:** linjen faller från frasen till en lodrät skena vid x=10 i vänstermarginalen, går rakt ner och svänger in mot citatet. Den korsar aldrig tidslinjens etiketter.
- Startpunkten mäts på frasens sista rad, vilket spelar roll när frasen bryts över flera rader.

### När den statiska versionen visas

Den animerade versionen visas bara när slutläget ryms. `STATIC_SEQUENCE_QUERY` (i `sequence-timeline.ts`) skickar de här skärmarna till den statiska versionen:
- `prefers-reduced-motion: reduce`
- telefoner: bredd under 900px och höjd under 1300px
- korta fönster: höjd under 640px
- fönster 900–999px breda och lägre än 660px

Skälet är att det animerade slutläget inte fick plats på de skärmarna: kalenderkortet klipptes, etiketter krockade och bildtexten låg över avtalet. Det mättes vid realistiska höjder, inklusive webbläsarens verktygsfält.

Alla telefoner och stående surfplattor får alltså den statiska berättelsen. Laptops från 1000px bredd och 640px höjd får den animerade.

Båda varianterna renderas på servern. En CSS-media query med samma lista (verktygsklasserna `static-sequence-only` och `animated-sequence-only` i `globals.css`) väljer vilken som syns innan JS körs, så att inget hoppar vid hydrering. Efter hydrering är bara den valda varianten monterad.

### Statisk version

Den statiska versionen har inget spår och ingen sticky-scen. I stället visas, i den här ordningen:
1. rubrik, ingress och knappar
2. de fyra stegen i ett rutnät (fyra kolumner på bred skärm, två på smal)
3. slutläget statiskt: avtal med markering, tidslinje, kalenderpost och linje

Det får inte finnas någon tom yta mellan stegen och slutläget.

### Tillgänglighet

- All text i scenen är riktig text i DOM:en.
- Bildtexterna (texten) är `aria-hidden`. En dold ordnad lista med de fyra stegen (`sr-only`) läses i stället av skärmläsare.
- Efter scroll döljs bara heroens knapprad. Rubriken (h1) och ingressen finns kvar för skärmläsare.
- Knappen i steg 04 går att nå med tangentbordet så länge den syns.
- Linjen och de flygande fraserna är `aria-hidden`.
- Ingen rörelse om det inte syns: animationen pausas när scenen är utanför skärmen.

## 2. Avtal och faktura möts

Den här sektionen har vanlig scroll. Rubrik: "Charged more than *you agreed?*" Underrubrik: "Pick an example. Every figure points back to the contract."

Det finns tre flikar, i ARIA:s tabs-mönster med piltangenter. Varje flik visar avtalsutdraget till vänster och fakturan till höger. Raderna som jämförs hamnar i jämnhöjd, och en tunn blå linje binder ihop dem. När en flik byts glider innehållet över mjukt (200 ms, ingen rörelse vid reducerad rörelse).

| Flik | Avtal | Faktura | Resultat |
|---|---|---|---|
| **Over the agreed price** | Service Agreement, Northwind Facilities. §2: monthly fee SEK 4,200. §6: "Prices may be adjusted once a year by CPI, capped at 3 % a year." | Invoice 4471, March 2026. Facility services SEK 4,200. Price adjustment +6.1 % SEK 256. | Allowed after indexation SEK 4,326. Charged SEK 4,456. **Overcharge SEK 130 a month**, källa §6. |
| **Billed after the contract ended** | Security Agreement, Guardline Security. §3: "The agreement ends on 31 August 2026 without further notice." | Invoice 2290, September 2026. Security patrol, September SEK 2,450. | **Billed outside the contract period: SEK 2,450**, källa §3. |
| **Needs review** | Service Agreement, Northwind Facilities. §2 lists only the monthly fee. | Invoice 4471. Window cleaning SEK 900. | **Needs review.** "No price for this line in the contract, so a person checks it instead of guessing." Ingen linje ritas, och i stället visas en streckad markering vid fakturaraden. |

Alla resultat visar etiketten "EXAMPLE · MADE-UP COMPANIES". Beloppen är exklusive moms.

## 3. Fotoband

- Full bredd och 480px höjd. Fotot är tonat mot svart bläck och papper och tillför ingen egen färg. Gult förekommer bara på överstrykningspennan i bilden.
- Motiv: skrivbord, pappershög, händer med överstrykningspenna. Inga ansikten.
- Rubrik ovanpå, nere till vänster: "For the people who read *the fine print* so no one else has to." Kursiven är gul.
- Bilden genereras i Higgsfield **först efter ägarens godkännande**, eftersom det kostar krediter. Tills dess används en platshållare med gradient från `#3a3c42` till `#17191e`.
- Bilden läggs i `web/public/` och visas med `next/image`. Alt-texten beskriver motivet.

## 4. Exempelrapport (`#example`)

- Rubrik: "What a *checked answer* looks like." Ordet "checked answer" har gul överstrykning, inte kursiv.
- Underrubrik: "Every line traced to the contract. Anything unclear goes to a person."
- Ett brett dokument, högst 980px, med rubriken "Check report", "Invoice 4471 · Northwind Facilities", "Against: Service Agreement, Dec 2025" och "Period: March 2026".

| Invoice line | Charged | Contract allows | Status |
|---|---|---|---|
| Facility services, March | 4,200 | 4,200 · §2 Monthly fee | Verified |
| Price adjustment +6.1 % | 256 | 126 · §6 CPI, capped at 3 % | Over by SEK 130 |
| Window cleaning | 900 | — · No price for this in the contract | Needs review |

Nederst står "**Reviewed before sending.** The window cleaning line has no price in the contract, so we flagged it instead of guessing. Ask Northwind which agreement it falls under." Bredvid sitter stämpeln "CHECKED · Every figure verified".

Statusarna ser ut så här:
- **Verified:** blå text på ljusblå botten.
- **Over by …:** svart text på gul botten.
- **Needs review:** grå text med kantlinje.

## 5. Förtroende (bläckblå)

Sektionen är i tvåspalt.
- **Vänster:** "AI proposes. Software verifies. *A person approves.*" Kursiven är gul. Under står "When a document is unclear, we say so instead of guessing." och länken "How we handle your documents →" till `/security`.
- **Höger:** tre rader, var och en med en linjeillustration i papperston och gul accent (SVG inline):
  1. **AI reads every clause.** And quotes the sentence each figure comes from.
  2. **Software redoes the maths.** Every date and amount, recomputed from the document.
  3. **A person signs off.** During the pilot, no answer leaves without review.

## 6. Pilotvillkor

Fyra kolumner med linjer emellan (två kolumner på mobil):

| Etikett | Värde | Text |
|---|---|---|
| Price | Free | During the pilot. |
| Reply | 2 working days | A personal answer by email. |
| Setup | None | No login, no new tool. Forward an email. |
| Retention | 30 days | Then we delete your documents. |

## 7. Avslutning

"Start with *one contract.*" Orden "one contract" har gul överstrykning. Under står "We reply within two working days." och knappen "Request a free check".

## Källhänvisningar

Varje §-märke på ett resultat, i jämförelsen och i rapporten, är en knapp. Klick eller Enter öppnar avtalsutdraget som en liten panel bredvid, med citatet ordagrant och den markerade frasen gul. Escape eller klick utanför stänger panelen. Knappen har `aria-expanded` och `aria-controls`.

Panelen visar kedjan **källa → beräkning → slutsats**, till exempel:
- §6 "capped at 3 % a year"
- 4,200 × 1.03 = 4,326
- Overcharge SEK 130

## Arkitektur

| Enhet | Typ | Ansvar |
|---|---|---|
| `web/src/content/examples.ts` | data | Alla exempel: avtalstext, fakturarader, belopp, datum och källor. Den enda platsen där siffrorna står. |
| `signature/sequence-timeline.ts` | ren logik | `p` → värden för varje element (opacitet, transform, överstrykning). Inga DOM-anrop. |
| `signature/signature-sequence.tsx` | klient | Spår, sticky-scen, scroll och utjämning. Skriver stilar direkt på element via refs, inte via React-state. |
| `signature/contract-sheet.tsx` | server | Avtalet med markerbara fraser. |
| `signature/deadline-result.tsx` | server | Tidslinjen och kalenderposten. |
| `signature/static-sequence.tsx` | server | Den statiska versionen: reducerad rörelse, telefoner och korta fönster. |
| `invoice-comparison.tsx` | klient | Flikar, utdrag, faktura och linje. |
| `source-reference.tsx` | klient | §-märket och panelen. |
| `example-report.tsx`, `trust-section.tsx`, `pilot-terms.tsx`, `photo-band.tsx` | server | Statiska sektioner. |

- `components/hero/` tas bort helt.
- Beroendena `three`, `@react-three/fiber` och `@types/three` tas bort.
- `HERO_STEPS` ersätts av stegen i `sequence-timeline.ts`.

Tjänstesidan för Invoice check använder samma siffror. Den importerar dem från `examples.ts`, så att ett belopp aldrig kan skilja sig mellan sidorna.

## Test

- **`sequence-timeline.test.ts`:** gränsvärden för varje fönster. `p` = 0 ger startläget och `p` = 1 slutläget. Bildtexternas fönster överlappar inte. Linjen ritas först när kalenderposten syns.
- **`examples.test.ts`:**
  - 4 200 × 1,03 = 4 326, och 4 456 − 4 326 = 130.
  - 4 200 × 6,1 % avrundat = 256.
  - 4 200 × 3 % = 126.
  - 31 dec 2028 minus tre månader är 30 sep 2028, en lördag. Närmast föregående arbetsdag är fredag 29 sep 2028.
  - Varje källcitat finns ordagrant i sitt avtalsutdrag.
- Befintliga tester för menyn ska fortsätta passera.

## Verifiering

- `tsc --noEmit`, `pnpm lint` och `pnpm test` efter varje steg.
- Playwright på desktop (1280 × 900) och mobil (390 × 844) vid `p` = 0; 0,4; 0,56; 0,8 och 1. Inga fel i konsolen, ingen horisontell scroll, och linjen ska inte korsa någon etikett. Kontrollen på 390 × 844 provar den statiska versionen.
- Den animerade versionen verifieras på laptopstorlekar som 1280 × 720, 1440 × 790 och 1440 × 900.
- Samma sida med emulerad reducerad rörelse: allt innehåll syns och inga tomma ytor finns.
- Flikarna och källmärkena kontrolleras med tangentbordet: Tab, piltangenter, Enter och Escape.

## Ordning

1. **Steg 1:** exempeldata och tidslinje med tester. Signatursekvensen, inklusive den statiska versionen för mobil och reducerad rörelse. 3D-heron tas bort.
2. **Steg 2:** avtal och faktura möts, samt källhänvisningarna.
3. **Steg 3:** exempelrapport, förtroende, pilotvillkor, avslutning och fotoband med platshållare.
4. **Steg 4 (efter godkännande):** fotot genereras i Higgsfield.

**Utanför den här specen:**
- Formuläret på `/free-check` och Neon
- Förtroendeuppgifterna: personuppgiftsansvarig, kontaktadress, arbetsnamnet och utkastmärkningen
- Tjänstesidornas layout, utöver att Invoice check importerar sina siffror från `examples.ts`
