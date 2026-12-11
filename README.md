# n8n AI Automation Workflows

**Two ready-to-import n8n workflows that put Claude to work on everyday office jobs: triaging IT support tickets and pulling data out of supplier invoices.** Each one logs to Google Sheets, emails the right people, and fails safe: if the AI answer is unusable, the item goes to a human instead of getting lost.

| Workflow | Saves | Nodes |
|---|---|---|
| [AI IT Helpdesk Ticket Triage](workflows/it-helpdesk-triage.json) | Reading, sorting and answering every ticket by hand | Webhook, Code, HTTP (Claude), Google Sheets, Gmail, IF |
| [AI Invoice Data Extractor](workflows/invoice-extractor.json) | Typing invoice details into a sheet and checking the maths | Gmail Trigger, Extract from File, Code, HTTP (Claude), Google Sheets, Gmail, IF |

## 1. AI IT Helpdesk Ticket Triage

Staff fill in a simple form ([demo/ticket-form.html](demo/ticket-form.html)). Within seconds they get an email with a ticket ID and a few safe things to try, the ticket is logged with a category and priority, and urgent problems reach the IT team straight away.

```mermaid
flowchart LR
    A[Ticket form] -->|POST /webhook/it-ticket| B[Validate Ticket<br/>clean fields, ticket ID]
    B --> C[Claude: Triage Ticket<br/>category, priority, reply]
    C --> D[Parse AI Triage<br/>safe fallback]
    D --> E[(Google Sheets<br/>Tickets)]
    D --> F[Gmail: reply to requester]
    D --> G{Urgent or high?}
    G -->|yes| H[Gmail: alert IT team]
    D --> I[Respond with ticket ID]
```

- **Categories:** Hardware, Software, Network, Account & Access, Email, Printer, Other
- **Priorities:** urgent (many people blocked or a security risk such as phishing), high (one person fully blocked), normal, low
- The prompt tells Claude to treat ticket text as data and never to ask for passwords.
- If Claude's answer can't be parsed or has an unknown category, the ticket is logged as `Other / normal`, marked `needs_human`, and the IT team is alerted.

## 2. AI Invoice Data Extractor

Suppliers email invoices as PDFs. The workflow reads each new one, has Claude extract the fields, then **checks the maths in code** rather than trusting the AI.

```mermaid
flowchart LR
    A[Gmail: unread invoice<br/>with PDF] --> B[Read PDF text]
    B --> C[Build extraction prompt]
    C --> D[Claude: Extract Fields<br/>vendor, dates, totals, lines]
    D --> E[Check Invoice<br/>subtotal + tax = total?<br/>lines add up? overdue?]
    E --> F[(Google Sheets<br/>Invoices)]
    E --> G{Needs review?}
    G -->|yes| H[Gmail: ask Accounts to review]
```

Two fictional test invoices are in [demo/sample-invoices](demo/sample-invoices): one correct, one with a total that doesn't add up (the PDF says 19,900, but 16,500 + 2,970 tax is 19,470), which the workflow flags for review.

## Set up (about 10 minutes)

1. In n8n, **Workflows > Import from File** and choose a file from `workflows/`.
2. Create three credentials and select them on the matching nodes:
   - **Header Auth** named `Anthropic API key`: name `x-api-key`, value your Anthropic API key
   - **Google Sheets OAuth2**
   - **Gmail OAuth2**
3. Make a Google Sheet with the headers in [sheet-templates/](sheet-templates) (tabs `Tickets` and `Invoices`) and paste its ID into the Sheets nodes.
4. Change `it-team@example.com` / `accounts@example.com` to real addresses.
5. For the helpdesk, set `WEBHOOK_URL` in `demo/ticket-form.html` to your n8n webhook URL, then activate the workflow.

The model is set in one line at the top of each prompt script (`claude-haiku-5-5` by default: fast and cheap for triage).

## How it's built

The JavaScript for every Code node lives in [`code-nodes/`](code-nodes) as normal files, so it can be reviewed and tested like any other code. `build_workflows.py` embeds it into the n8n JSON.

```bash
npm test                      # unit tests for every Code node, plus a check that all connections are valid
python3 build_workflows.py    # rebuild workflows/*.json after editing code-nodes/
node tests/mock_anthropic.js  # optional: a fake Claude API on :8787 for offline runs
```

The tests cover clean input, missing fields, bad emails, valid AI answers, broken AI answers, correct invoices, and invoices with wrong totals or past due dates.

## Adapting it for a client

The same pattern (trigger, clean, ask AI for strict JSON, validate in code, log, notify) fits many jobs: sorting customer emails, reading CVs, extracting data from purchase orders or lab reports, answering WhatsApp leads. Swap the trigger and the prompt; the safety net stays the same.

---
Built by Arslan Nawaz, IT/MIS professional. Want an AI workflow like this for your team? Get in touch.
