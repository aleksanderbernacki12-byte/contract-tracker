# Syntetisk corpus

Tolv påhittade avtal (`NN_namn.txt`) med facit i `expected/NN_namn.json`. Facit är skrivet för hand innan någon AI körts.

## Konventioner

- **Vår part** är alltid Fastighets AB Exempelgården. `counterparty_name` är den andra parten.
- **Referensdatum** för granskningsgrinden är `2026-10-01`, så att utvärderingen ger samma resultat oavsett när den körs.
- **`expected_deadline`** är första uppsägningsdeadline för avtal som förlängs automatiskt, och slutdatum för tidsbestämda avtal. Värdet är `null` när avtalet ska till granskning.
- **Lediga dagar:** en deadline som infaller på en helg, en svensk helgdag eller midsommar-, jul- eller nyårsafton flyttas till föregående vardag. Slutdatum för tidsbestämda avtal flyttas inte.
- **Tyst fel:** grinden säger ok och deadline skiljer sig från facit. Ett ok-beslut på ett avtal med `needs_review: true` räknas alltid som tyst fel.
- **`milestone_keywords`:** varje nyckelord ska finnas i minst ett extraherat ekonomiskt åtagande. Extra åtaganden ger inget avdrag.
- `termination_clause_quote` och `extraction_confidence` jämförs inte mot facit. Citatet kontrolleras av grinden.
