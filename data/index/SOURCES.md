# Indexkällor

`SE_KPI.csv` (KPI 1980=100) sammanfogas ur:

- SCB, Konsumentprisindex (KPI), totalt, 1980=100 efter tabellinnehåll och månad, serie "KPI, fastställda tal" (000004VU), https://api.scb.se/OV0104/v1/doris/sv/ssd/START/PR/PR0101/PR0101A/KPItotM. 552 månader, 1980-01 till 2025-12.
- SCB, Ombasade serier för fastställda KPI-tal efter tabellinnehåll och månad, serie "Fastställda KPI-tal enl. 2020=100 ombasat till 1980=100" (000007MM), https://api.scb.se/OV0104/v1/doris/sv/ssd/START/PR/PR0101/PR0101A/KPI2020M1980. 8 månader, 2026-01 till 2026-08.

Filen genereras av `scripts/fetch_index.py` och får inte redigeras för hand.
Uppdelningen beror på att KPItotM är markerad "uppdateras ej efter 2025M12" och att KPI2020M1980 är SCB:s egen ombasade fortsättning av 1980=100-serien.
Skriptet vägrar köra om de två serierna överlappar.

Hämtad 2026-10-03. 560 månader, senaste 2026-08 (419.40).
