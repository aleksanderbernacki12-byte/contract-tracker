# Formulärets lägen på /free-check

Beslut 2026-10-08, efter en extern granskning av sajten.

## Bakgrund

Formuläret sparar anmälningar i Neon (65c8e25). Det saknar sändläge och ett riktigt bekräftelseläge, och ett databasfel ger en kraschsida. Granskningens påstådda horisontella overflow på mobil gick inte att återskapa (320–1024 px, med och utan JavaScript). Heron lämnas orörd: dokumentet syns direkt efter hydrering och är bara dolt utan JavaScript.

## Ändringar

1. **Sändläge.** Medan anmälan skickas är knappen låst och visar "Sending…".
2. **Bekräftelse.** När anmälan har sparats ersätts formuläret av en ruta med `role="status"`:
   - rubrik: "Request received."
   - text: "We’ll reply by email within two working days."
   Formuläret visas inte igen, så samma anmälan kan inte skickas två gånger.
3. **Databasfel.** `requestPilot` fångar fel från Neon, loggar dem med `console.error` och returnerar status `failed`. Besökaren ser: "Something went wrong on our side, and nothing was saved. Please try again in a minute."
   - **Fälten ligger kvar.** React 19 tömmer formuläret efter varje inskick. Vid `invalid` och `failed` skickar `requestPilot` därför tillbaka de inskickade värdena (e-post, företag och kryssrutor), och formuläret fyller i dem igen som standardvärden. Det gäller även `invalid`, som tömmer fälten i dag.
4. **Kryssrutan.** Kryssrutorna linjeras mot första textraden, så att "Revenue check (coming soon): I’m interested" ser rätt ut när den bryts på 320 px.

## Utanför

- startläge för heron utan JavaScript
- notis till operatören vid ny anmälan
- spamskydd

## Verifiering

- Ett enhetstest: när inskicket kastar ett fel blir statusen `failed`, och det kontrolleras på servern.
- `tsc --noEmit`, `pnpm lint`, `pnpm test`.
- Playwright på 320 och 1280 px: ogiltig anmälan, sändläge, databasfel (utan `DATABASE_URL`) och att fälten ligger kvar efter fel.
