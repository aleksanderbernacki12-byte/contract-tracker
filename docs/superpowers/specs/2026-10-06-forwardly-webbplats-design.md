# Design: Forwardlys webbplats, version 2

**Datum:** 2026-10-06
**Ersätter:** startsidan i commit 2111590, en pilotsida i stil A med kort och formulär.
**Prototyp:** `.superpowers/brainstorm/50096-1791233216/content/paper-prototype.html` (gitignorerad). Alla värden som behövs står i den här specen.

## Bakgrund och beslut

| Fråga | Beslut |
|---|---|
| Köpare | Företagens backoffice: ekonomi, juridik och konsult, i bolag med cirka 20–200 anställda. Idéer om AI-infrastruktur hör inte hit. |
| Paketering | Hybrid på sikt. Fokus nu på "pengarna i dina avtal": Contract deadlines, Invoice check och Revenue check. Ett paket för konsultbolag kommer när det finns betalande kunder. |
| Startsidan | Stilren och modern, med lite text. Verktygen presenteras under **Services** i menyn, inte på startsidan. |
| Nivå | Legora.com är riktmärke för hur avancerad upplevelsen ska kännas. |
| Bärande element | Realtids-3D i webbläsaren, utan video. |
| Identitet | "Ink & highlighter": papper, bläck, överstrykningspenna och stämpel. |
| Stack | Befintliga Next.js 16 i `web/`, med three.js via React Three Fiber. |

### Får inte likna Legora

Legora är verksamt i en närliggande bransch. Därför används inte:
- glasskivor som staplas (Legoras signatur)
- frostade "piller" som fälls ut
- mörkgrönt som accentfärg
- enbart grotesk typografi
- en filmisk stadsvideo överst

## Identitet

| Token | Värde | Används till |
|---|---|---|
| `paper` | `#f3f0e8` | Sidbakgrund och scenbakgrund |
| `ink` | `#17191e` | Text och primärknappar |
| `ink-soft` | `#5f625f` | Sekundär text |
| `seal` | `#1f2a5c` | Sigill, logotyp, kursiv accent i rubriker och kantlinje på anteckningar |
| `highlight` | `#f2c94c` | Överstrykningen i scenen (opacitet 0,75) |
| `sheet` | `#fbfaf6` | Pappersytan |

- **Typsnitt:** Newsreader (serif, vikt 300–500) för rubriker. Geist för gränssnitt och brödtext. Geist Mono för stegräknare och paragrafhänvisningar. Alla laddas via `next/font/google`.
- **Logotyp:** ett cirkulärt sigill, alltså en ring med en fylld prick i `seal`, följt av "Forwardly" i Newsreader. Pilsymbolen och den gröna paletten tas bort.
- **Knappar:** fyllda i `ink` med 8 px hörnradie.

## Sidor och navigation

**Meny:**
- **Vänster:** logotyp
- **Mitten:**
  - Services ▾
  - Security
  - About
- **Höger:** knappen "Free check" → `/free-check`

**Services ▾** är en megameny i två kolumner:

| Post | Undertext | Mål |
|---|---|---|
| Contract deadlines | Notice dates in your calendar | `/services/contract-deadlines` |
| Invoice check | Charged more than agreed? | `/services/invoice-check` |
| Revenue check | Charging less than you could? · *Coming soon* | `/services/revenue-check` |
| For consultancies | Coming later | ingen länk |

Menyn öppnas med hover och med tangentbordsfokus, och stängs med Escape. På mobil blir menyn en panel som öppnas med en knapp.

**Sidor:**
- `/`: startsidan, se nedan
- `/free-check`: pilotformuläret, flyttat från startsidan. Det får en tredje kryssruta, "Revenue check (coming soon): I'm interested", för att mäta intresset. Formuläret sparar ingenting förrän Neon är kopplat, och sajten publiceras inte innan dess.
- `/services/contract-deadlines`, `/services/invoice-check` och `/services/revenue-check` (steg 2)
- `/security`, `/privacy` och `/about` (steg 3)
- **Sidfot:** © 2026 Forwardly (working name) · Security · Privacy · About

## Startsidan

Tre sektioner, inget mer.

### 1. Pappersscenen

En scrollsekvens som står still på skärmen medan man scrollar. Spåret är 520 vh högt, och scenen fyller hela skärmen.

**Ovanpå scenen, när sidan laddas:**
- Rubriken "Your contracts, *checked.*" i Newsreader 300. Ordet "checked." är kursivt och i `seal`.
- Meningen "Forward the paperwork. We tell you what it means for your money."
- Knappen "Request a free check" → `/free-check`

Texterna är arbetsversioner och kan bytas utan att designen ändras.

**Scenen har tre dokument**, alla stående A4-ark (2,4 × 3,39 enheter, 0,022 tjocka):

| Dokument | Undertitel | Utspridd position (x, y, z, rotation y) | Position i högen | Markerad rad | Anteckning |
|---|---|---|---|---|---|
| Invoice 4471 | Northwind Facilities · March 2026 | −2,85, 0,25, 0,35, 0,12 | 0,06, 0, 0,05, 0,05 | 8 | **§6** Price +6.1 % · contract caps it at 3 % |
| Customer Agreement | Linden Retail · signed 2024 | 2,85, 0,25, 0,35, −0,12 | −0,05, 0,03, −0,03, −0,04 | 10 | **§5** CPI increase allowed · not yet invoiced (anteckningen till vänster om raden) |
| Service Agreement | Northwind Facilities · signed Dec 2025 | 0, 0,55, −0,35, 0 | 0, 0,06, 0, 0 (överst) | 5 | **§4.2** Give notice by 29 Sep 2028 |

- **Texturerna** ritas på en canvas på 1024 × 1448 px: rubrik i Newsreader, undertitel och 18 gråa textrader. På fakturan visas raderna 5–11 som två kolumner.
- **Företagsnamn och belopp är påhittade exempel.** Etiketten "Example documents" (Geist Mono, 11 px, `ink-soft`) visas centrerad ovanför stegräknaren. Den har samma opacitet som anteckningarna.
- **Ordningen i** (används i tidslinjen nedan): 0 = Invoice 4471, 1 = Customer Agreement, 2 = Service Agreement.
- **Sigillet** har en dubbelring och texten "FORWARDLY / CHECKED / EVERY FIGURE VERIFIED" i `seal`, med en nött bläckstruktur. Det ligger på det översta dokumentet, roterat −0,22 rad.
- **Stämpeln** har en fot i `seal`, ett handtag och en knopp i mörkt trä (`#3b2d23`).
- **Ljus och skugga:** riktat ljus snett ovanifrån med mjuka skuggor (VSM) på ett osynligt golv, samt miljöljus från RoomEnvironment.
- **Kameran** har bildvinkeln 34° på desktop och 50° i stående format.
- **Stående format har en egen komposition:**
  - Arken överlappar som en hand kort, i stället för att ligga bredvid varandra.
  - Taggarna visas som en lista överst, i stället för vid sina markeringar.
  - Stämpeln lyfts uppåt och bakåt, i stället för åt höger.
  - Resultatet är att arken blir ungefär dubbelt så stora på 390 px bredd och att inga taggar klipps.

**Tidslinje.** Scrollprogressen `p` går från 0 till 1 och jämnas ut mot målvärdet med faktorn 0,075 per bildruta.

| Händelse | Fönster (start, längd) |
|---|---|
| Rubriken tonar ut och glider uppåt | 0 → cirka 0,14 (opacitet 1 − 7p) |
| Kameran sänker blicken till dokumenten | 0, 0,3 |
| Stegtexten tonar in | 0,1, 0,06 |
| Överstrykningen sveper, dokument i | 0,3 + i·0,045, 0,12 |
| Anteckningarna tonar in, dokument i | 0,5 + i·0,03, 0,05 |
| Anteckningarna tonar ut | 0,68, 0,04 |
| Dokumenten läggs i en hög | 0,7, 0,14 |
| Stämpeln blir synlig | från 0,74 |
| Stämpeln sänks | 0,78, 0,1 |
| Sigillet trycks | 0,885, 0,02 |
| Stämpeln lyfter och flyttas åt höger | 0,925, 0,075 |

Utjämningen följer en ease-in-out-kurva (kubisk). Dokumenten gungar svagt så länge de inte ligger i högen.

**Stegtexten** visas nertill och centrerat. Den har en räknare i Geist Mono ("01 / 04"), en rubrik i Newsreader 300 och en undertext:

| Steg | När | Rubrik | Undertext |
|---|---|---|---|
| 1 | p < 0,3 | Forward a document. | Email a contract or an invoice as it is. No login, no new tool. |
| 2 | p < 0,5 | We read every clause. | Dates, prices and index clauses, each tied to the sentence it came from. |
| 3 | p < 0,7 | Software checks every figure. | Plain code recomputes each date and amount against the document. |
| 4 | annars | You get a checked answer. | Deadlines in your calendar. Overcharges with the exact amount. |

Till höger finns en lodrät stegindikator med fyra streck, där det aktiva strecket är mörkt och längre.

### 2. Förtroende

Ett påstående och en mening:
- Rubrik: "AI proposes. Software verifies. A person approves."
- Mening: "Every figure comes with the sentence it came from. When a document is unclear, we say so instead of guessing."
- Länk: "How we handle your documents →" → `/security`

Rubriken är stor och centrerad. Inga kort och inga listor.

### 3. Avslutning

- Rubrik: "Start with one contract."
- Mening: "Free during the pilot. A personal reply within two working days."
- Knapp: "Request a free check" → `/free-check`
- Därefter sidfoten

## Teknik

**Nya beroenden:** `three`, `@react-three/fiber` och `@types/three`, plus `vitest` för tidslinjens tester. drei behövdes inte: miljöljuset kommer från three.js egen RoomEnvironment. Inga andra animationsbibliotek används.

**Filer i `web/src/`:**

| Fil | Ansvar |
|---|---|
| `app/page.tsx` | Startsidan. Serverkomponent som renderar de tre sektionerna. |
| `components/hero/hero-section.tsx` | Klientkomponent med spåret, den fasta scenen, HTML-lagret (rubrik, stegtext, stegindikator, anteckningar) och reservlägena. Scenen laddas med `next/dynamic` och `ssr: false`. |
| `components/hero/paper-scene.tsx` | Canvas, kamera, ljus, golv, dokument, stämpel och sigill. |
| `components/hero/paper-sheet.tsx` | Ett dokument: textur, överstrykning och ankare för anteckningen. |
| `components/hero/stamp.tsx` | Stämpeln. |
| `components/hero/scene-timeline.ts` | Rena funktioner från `p` till tillstånd: `sheetPose`, `highlightProgress`, `tagOpacity`, `stampPose`, `sealOpacity`, `activeStep`. Alla fönster från tidslinjen ovan som konstanter. |
| `components/hero/use-scroll-progress.ts` | Spårets scrollprogress, 0–1. |
| `components/hero/textures.ts` | Canvastexturerna för dokument och sigill. |
| `components/site-header.tsx` | Ny meny med megamenyn Services. |
| `app/free-check/page.tsx` | Pilotformuläret. |

**Anteckningarna** är HTML-element. Deras position räknas fram genom att ankarpunkten projiceras till skärmen varje bildruta, så de blir skarpa och läsbara.

**Reservlägen:**
- **`prefers-reduced-motion: reduce`:** inget scrollspår. Scenen renderas en gång i slutläget med högen och sigillet, och de fyra stegen visas som en vanlig lista under den.
- **WebGL saknas:** rubrik, knapp och de fyra stegen visas som text utan canvas.
- **Stående format:** pixelförhållande högst 1,5 och en enklare skuggtyp.
- **Prestanda:** renderingen pausas när scenen inte syns (IntersectionObserver), och pixelförhållandet är högst 2 på desktop.

**Tillgänglighet:**
- Canvas är `aria-hidden`.
- All information i scenen finns också som text.
- Megamenyn går att använda med tangentbordet.

## Textregler

- All text på sajten skrivs på engelska.
- Inga påhittade siffror, kunder, citat eller logotyper. Exemplen i scenen märks "Example".
- **Lova bara det som är verifierat:**
  - Revenue check märks "Coming soon".
  - Indexkontrollen gäller bara svensk KPI.
  - Pilotlöftet är "personal reply within two working days".
- **Security och Privacy innehåller bara det som är sant i dag:**
  - Dokumenten läses av vår AI-leverantör, Anthropic.
  - En människa granskar varje svar.
  - Påståenden om lagring, radering och träning skrivs som utkast, och **ägaren bekräftar dem innan sajten publiceras**.
- **Att bekräfta innan publicering (utkasten från steg 3):**
  - **Alla kunddokument går via Anthropics API**, där de kommersiella villkoren gäller: ingen träning och radering inom 30 dagar.
    - Fakturaverktyget för concierge kör alltid via API:t (`--keychain-account`).
    - Mejlboten kräver API:t när `pilot = true`.
    - Kvar att göra: `python -m contract_tracker` och utvärderingsskripten kör fortfarande på prenumerationen. De får bara användas för syntetiska dokument.
  - **Dokumenten raderas faktiskt 30 dagar efter svaret.**
    - Kommandot `python -m contract_tracker.mailbot purge --confirm` raderar hela konversationen ur Gmail och raderna ur databasen. Utan `--confirm` listar det bara.
    - Kvar att göra:
      - Kör kommandot dagligen, manuellt eller via launchd. Testkör det först utan `--confirm`.
      - Radera concierge-filerna i `corpus-invoices-real/` för hand.
      - Radera för hand det som `purge` inte tar:
        - mejl som fastnat som `pending` längre än botens sju dagars återblick
        - avtal som aldrig godkänts och ligger kvar i `awaiting_review`
        - operatörens kopior (bcc) om operatörsadressen är ett annat konto än botens
      - Ett godkännande utan kalenderhändelser startar inte om klockan. Avtalet raderas då 30 dagar efter att mejlet kom in, inte efter svaret.
  - **Platshållarna är ifyllda:** ort för personuppgiftsansvarig (beslut 2026-10-08: namn + ort, ingen gatuadress) och en ny dedikerad kontaktadress på Privacy, Security och Data processing.
  - **En människa granskar varje svar under piloten.**
    - Med `pilot = true` skickar mejlboten bara ett mottagningskvitto. Allt annat väntar på `approve`.
    - Kvar att göra: sätt `pilot = true` i `mailbot.toml` innan den första riktiga kunden.
  - **Juridisk grund, roll och personuppgiftsbiträdesavtal är bestämda.** Klart 2026-10-08: Forwardly är biträde för dokumenten under `/data-processing`, som kunden godtar genom att skicka dokument. Anmälningar sparas på berättigat intresse.
  - **Mejlboten ligger på Google Workspace, inte konsument-Gmail.** Konsument-Gmail har inget biträdesavtal, så som biträde behöver Forwardly Workspace med Googles Cloud Data Processing Addendum. Sidorna säger redan "Google Workspace".
  - **Formuläret på `/free-check` skickar inte e-post i URL:en.** Klart 2026-10-07 (220a929): formuläret skickar inget och säger det, och `method="post"` håller adressen borta från URL:en även före hydrering. Kopplat till Neon 2026-10-08: en server action validerar och sparar i `pilot_requests`. Kvar: skapa databasen via Vercel Marketplace (Frankfurt), kör `web/db/pilot-requests.sql` och sätt `DATABASE_URL`.
  - **Pilotanmälningar sparas i 12 månader efter senaste kontakt.** Beslut 2026-10-08. Ingenting raderar dem automatiskt än.
  - **"No cookies, no analytics" stämmer fortfarande** efter Vercel och Neon.
  - **Utkastmärkningen "Draft · to be confirmed before launch" är borttagen** från Security och Privacy.

## Verifiering

- `tsc --noEmit` och `pnpm lint` efter varje steg.
- Playwright-skärmdumpar på desktop (1280 × 900) och i stående format (390 × 844) vid p = 0, 0,4, 0,6 och 1. Inga fel i konsolen och ingen horisontell scroll.
- Samma sida med emulerad reducerad rörelse: slutläget och stegen visas som text.
- Megamenyn kontrolleras med hover, med tangentbordet (Tab, Escape) och på mobil.

## Ordning

1. **Steg 1:**
   - palett och typsnitt
   - ny meny med megamenyn Services
   - startsidan med scen, förtroende och avslutning
   - `/free-check`
2. **Steg 2:** de tre tjänstesidorna. Struktur per sida:
   - rubrik och ett stycke
   - tre korta steg
   - exempel på svar
   - begränsningar
   - knapp

   Revenue check blir en sida som säger "Coming soon" och uppmanar till intresseanmälan.
3. **Steg 3:** Security, Privacy och About, som utkast ägaren granskar.

**Utanför den här specen:**
- Neon och lagring av anmälningar
- publicering på Vercel
- domän och varumärkeskontroll av "Forwardly"
- prissida
- inloggning
