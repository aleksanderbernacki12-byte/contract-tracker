# Korpus: faktura mot avtal

Syntetiska avtal (`contracts/`) och fakturor (`invoices/`). Facit i `expected/<faktura>.json` är skrivet för hand innan någon AI körts.

## Konventioner

- **Vår part** är Fastighets AB Exempelgården, org.nr 559900-0001. Leverantören är den andra parten.
- **Indexvärden** kommer från `data/index/SE_KPI.csv` (SCB). Facit räknas fram för hand med Python `Decimal`, aldrig med `invoice_check`.
- **Facitformat:** `contract` (filnamn utan ändelse i `contracts/`), `terminated_per` (datum eller `null`), `needs_review`, `outcome` (`ok`, `deviation` eller `review`), `findings` (lista med `kind` = `price` eller `period`, `invoice_line` = radnummer från 0 eller `null` för period, `difference` = överdebitering som sträng med två decimaler) och `note`.
- **Valuta:** `difference` och toleransen 1 kr räknas i avtalets valuta.
- **Tyst fel:** grinden säger ok, och utfallet eller fynden skiljer sig från facit. En differens som avviker mer än 1 kr från facit räknas som fel. Ett ok-beslut på en faktura med `needs_review: true` är alltid ett tyst fel.
- Rader som inte finns i avtalet (`unmatched_line`) ingår inte i jämförelsen. De är upplysningar, inte anklagelser.
- **Upphov:** en subagent skrev korpusen med tillgång bara till reglerna, facitformatet och indextabellen, inte till prompterna, koden eller de andra korpusarna. En andra agent kontrollerade facit före körningen.
