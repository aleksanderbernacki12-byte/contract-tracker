# Design: mejldemo, delprojekt 2

**Datum:** 2026-10-01
**Bygger på:** spiken i `docs/spike-plan.md` och `docs/spike-resultat.md` (GO). Datummotorn, granskningsgrinden och modellerna återanvänds oförändrade.

## Mål

En demo för presumtiva kunder som håller löftet "Drop & Forget". Kunden vidarebefordrar ett signerat avtal till en e-postadress. Inom ett par minuter kommer ett svar med deadlines och en kalenderinbjudan. Om avtalet är oklart kommer i stället en förklaring av vad som är oklart. Kunden behöver ingen inloggning och inget nytt verktyg.

## Beslut

| Fråga | Beslut |
|---|---|
| Första användare | Ingen bestämd. Vi bygger en demo för presumtiva kunder. |
| Inläsning | Kunden vidarebefordrar avtalet till en e-postadress. |
| Granskning | Svarsmejlet förklarar vad som är oklart. Operatören får en dold kopia och skickar inbjudan efter sin granskning. |
| Drift | Hybrid: lokalt på operatörens Mac med `claude -p` under utvecklingen, Anthropics API med månadsgräns för externa demor. Ett konfigurationsval styr vilket som används. |
| Brevlåda | Ett nytt Gmail-konto via IMAP och SMTP med applösenord. |
| Vår part | Avgörs från avsändarens adress, namn och signatur. Om det är oklart rapporteras det som en tvetydighet och avtalet går till granskning. |
| Arkitektur | En lokal brevbot i samma repo, med utbytbar mejlkälla och utbytbar extraktion (alternativ A). |

## Flöde

```
Gmail-inkorg ──IMAP──▶ bot ──▶ tillåten avsändare? ──nej──▶ ignoreras utan svar
                                  │ ja
                                  ▼
                       redan behandlad (Message-ID)? ──ja──▶ hoppas över
                                  │ nej
                                  ▼
                 bilagor → avtalstext (alla bilagor i ett mejl = ett avtal)
                                  │ ingen bilaga / ingen text / formatet stöds inte ──▶ svar "kan inte läsas"
                                  ▼
                 extraktion (med avsändarens uppgifter)
                                  │ fel ──▶ nytt försök vid nästa hämtning, efter 3 försök svar "tekniskt fel"
                                  ▼
                 granskningsgrind ──behöver granskas──▶ svar med förklaring, dold kopia till operatören
                                  │ ok
                                  ▼
                 datummotor → svar med sammanfattning + en inbjudan per datum som kräver åtgärd
```

## Komponenter

De nya modulerna ligger i `src/contract_tracker/mailbot/`. Varje modul har ett ansvar och testas för sig.

| Modul | Ansvar | Gränssnitt |
|---|---|---|
| `mail_source` | Hämtar nya mejl. | `MailSource.fetch_new() -> list[IncomingMail]`. `IncomingMail` har `message_id`, `sender_address`, `sender_name`, `subject`, `body_text`, `headers` och `attachments` (filnamn, innehåll). `ImapMailSource` hämtar från Gmail. En webhookkälla kan ersätta den i molnversionen. |
| `contract_text` | Slår ihop bilagorna till en avtalstext. | `contract_text(attachments) -> ContractText \| Unreadable`. Stödjer PDF via `pypdf` och `.txt`. En PDF utan textlager ger `Unreadable("behöver OCR")`. Varje bilaga får en rubrik med sitt filnamn i texten. |
| `extraction` (befintlig) | Text och avsändare blir `ExtractedTerms`. | `Extractor.extract(text, sender) -> ExtractedTerms`. `ClaudeCliExtractor` kör det nuvarande `claude -p`-anropet. `ApiExtractor` använder `client.messages.parse()` med `claude-opus-5-5`. Det fasta "vår part" ersätts av `SenderContext` (adress, namn, signatur). |
| `store` | Tillstånd i SQLite. | Tabeller för mejl, avtal och skickade händelser (se nedan). |
| `invites` | Skapar kalenderinbjudningar. | En `METHOD:REQUEST`-inbjudan per datum som kräver åtgärd, med `ORGANIZER` satt till botens adress och `ATTENDEE` till avsändaren. Varningen blir en `VALARM` 14 dagar innan. UID:t är `avtals-id:typ:period`, som i spiken. |
| `replies` | Formulerar svaren på svenska. | Tre funktioner: resultat, behöver granskas och kan inte läsas. Varje svar läggs i samma tråd som kundens mejl (`In-Reply-To`/`References`). Grindens tekniska skäl översätts till vardagsspråk. |
| `mail_sender` | Skickar mejl. | `MailSender.send(message)`. `SmtpMailSender` skickar via Gmail. |
| `bot` | Flödet ovan. | `process(mail)` för ett mejl och `run_forever(interval=60s)`. Startas med launchd. |
| `operator` | Operatörens kommandon. | `python -m contract_tracker.mailbot approve <avtals-id> [--set fält=värde ...]` validerar mot `ContractTerms` och skickar inbjudningarna. `list` visar avtal som väntar på granskning. |

Kalenderhändelser utan åtgärd: ett tills vidare-avtal utan bindningstid ger ett svar i stil med "Inget datum att bevaka – kan sägas upp när som helst med 3 månaders varsel". Ett tidsbestämt avtal utan option får en inbjudan på slutdatumet.

## Ändringar i prompten

1. **Avsändarens part.** Prompten får avsändarens adress, namn och signatur och regeln: "Avgör vilken avtalspart avsändaren företräder. Om det inte går att avgöra, beskriv det i `ambiguities`." Optionens innehavare (`us`) syftar på avsändarens part.
2. **Svenska i fria textfält.** `ambiguities` och beskrivningarna av ekonomiska åtaganden skrivs på svenska. Det uppfyller krav 5 från spiken.

## Datamodell (SQLite)

- `messages`: `message_id` (primärnyckel), `sender_address`, `subject`, `received_at`, `status` (`pending` | `done` | `failed`), `attempts`, `contract_id`.
- `contracts`: `id`, `message_id`, `sender_address`, `counterparty_name`, `extracted_json`, `decision` (`ok` | `needs_review` | `unreadable`), `reasons_json`, `status` (`sent` | `awaiting_review` | `approved`), `created_at`.
- `sent_events`: `contract_id`, `kind`, `period`, `date`, `uid`, `sent_at`. Den används i molnversionen för att uppdatera och ta bort händelser.

## Felhantering och skydd

- **Tillåtelselista.** Bara avsändaradresser eller domäner som operatören har lagt in behandlas. Övriga mejl ignoreras utan svar. Det hindrar att någon annan förbrukar abonnemangets kvot eller skickar in avtal via operatörens personliga konto.
- **Inga mejlloopar.** Mejl med `Auto-Submitted` som inte är `no`, `Precedence: bulk/auto_reply/list` eller avsändaren botens egen adress besvaras aldrig.
- **Omförsök.** Om extraktionen misslyckas förblir mejlet `pending` och görs om vid nästa hämtning. Efter 3 misslyckade försök skickas "tekniskt fel, vi återkommer" med kopia till operatören, och mejlet markeras `failed`.
- **Hellre ett svar för mycket än inget.** Ett mejl markeras `done` först när svaret har skickats. En krasch mitt i kan ge ett dubbelt svar, men aldrig inget svar.
- **Hemligheter.** Gmails applösenord och API-nyckeln ligger i macOS-nyckelringen och hämtas med `security find-generic-password`. Övriga inställningar ligger i en git-ignorerad konfigurationsfil: brevlåda, operatörens adress, tillåtelselista och val av extraktion (`cli` | `api`).

## Testning

- **Enhetstester med TDD, utan AI och nätverk:** `contract_text`, `replies` (inklusive översättningen av skäl), `store` (inga dubbletter, räkning av försök), tillåtelselistan och skyddet mot mejlloopar, `invites` (`METHOD:REQUEST`, `VALARM`, stabilt UID) och `operator approve`.
- **Hela flödet med påhittade delar:** `bot.process` körs med en falsk mejlkälla, en falsk extraktion och en falsk avsändare. Det täcker alla svarstyper, omförsök, dubblettmejl, avsändare utanför tillåtelselistan och automatiska svar.
- **Regressionstest av extraktionen:** `evaluate.py` får en påhittad avsändare med signatur per korpus i stället för `our_party`. Den syntetiska och den blinda korpusen körs en gång var och kräver 0 tysta fel. Ett nytt syntetiskt fall läggs till: ett avtal från en privat Gmail-adress utan signatur, som ska till granskning.
- **API-vägen:** `ApiExtractor` testas med ett enda riktigt anrop när operatören har skapat en API-nyckel med månadsgräns i Anthropic Console.

## Klart när

1. `pytest` går igenom och `mypy --strict` ger inga fel.
2. Utvärderingen ger 0 tysta fel på den syntetiska och den blinda korpusen.
3. **Provet från början till slut** fungerar. Operatören skickar avtal 01, avtal 08 och en PDF utan textlager från en tillåten adress. Svaren kommer inom cirka 2 minuter, och inbjudningarna hamnar på rätt dag i både Gmail och Outlook. Ett omskickat mejl ger inget nytt svar. `approve` på avtal 08 skickar inbjudan.
4. Boten startar av sig själv med launchd och klarar en omstart av datorn.

## Utanför delprojektet

Drift i molnet med en webhook från en e-posttjänst, Word-filer, OCR, flera kunder med egna inloggningar, webbgränssnitt, betalning, webhooks från Scrive eller DocuSign, samt uppdatering eller borttagning av redan skickade inbjudningar.

## Risker att pröva tidigt

- **Hur Gmail och Outlook visar inbjudningar** från ett vanligt Gmail-konto, och om båda visar "Acceptera" för `METHOD:REQUEST` utskickad via SMTP. Det prövas i första steget av implementationen, innan resten byggs ovanpå.
- **Gmails gränser för SMTP-utskick.** De är inget problem i demoskala, men noteras inför molnversionen.

## Resultat: inbjudningar (prövat 2026-10-01)

Boten kör på ett plusalias av ett befintligt Gmail-konto (`…+avtal@gmail.com`), eftersom ett nytt Google-konto krävde ett telefonnummer som inte redan används. Ett Gmail-filter lägger aliasets mejl i etiketten "Avtal", och boten läser bara den mappen (`imap_folder`, `login_address` i `mailbot.toml`).

`scripts/send_test_invite.py` till ett Hotmail-konto, läst i Outlook för iOS: inbjudan känns igen med OSA-knapp, hamnar som heldag den 15 mars 2027, påminnelsen ligger 14 dygn före och händelsen läggs in preliminärt innan mottagaren svarar. Organisatören visas som `+avtal`-adressen. Avsändarraden lyder "<kontot> Åt <+avtal-adressen>", eftersom Gmail anger det underliggande kontot som skickande konto. Det fungerar, men inför kunddemor ser en egen adress på en egen domän mer professionell ut.
