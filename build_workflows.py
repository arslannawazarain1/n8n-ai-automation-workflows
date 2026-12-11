"""Build the importable n8n workflow files from the Code-node scripts in code-nodes/.

Keeping the JavaScript in real .js files means it can be unit-tested (see tests/)
and reviewed in a normal diff; this script embeds it into the n8n JSON.

    python build_workflows.py
"""
import json
import uuid
from pathlib import Path

HERE = Path(__file__).parent
CODE = HERE / "code-nodes"
NS = uuid.UUID("6f1c2b1e-9c1d-4e55-9a51-1a2b3c4d5e6f")  # stable ids between builds


def nid(name):
    return str(uuid.uuid5(NS, name))


def node(name, type_, version, x, y, params, creds=None, **extra):
    n = {"parameters": params, "id": nid(name), "name": name, "type": type_,
         "typeVersion": version, "position": [x, y]}
    if creds:
        n["credentials"] = creds
    n.update(extra)
    return n


def code(name, file, x, y):
    return node(name, "n8n-nodes-base.code", 2, x, y, {"jsCode": (CODE / file).read_text()})


def claude(name, x, y):
    """HTTP Request to the Anthropic Messages API. The request body is built in the
    previous Code node, so the prompt lives in a testable file, not in an expression."""
    return node(name, "n8n-nodes-base.httpRequest", 4.2, x, y, {
        "method": "POST",
        "url": "https://api.anthropic.com/v1/messages",
        "authentication": "genericCredentialType",
        "genericAuthType": "httpHeaderAuth",
        "sendHeaders": True,
        "headerParameters": {"parameters": [{"name": "anthropic-version", "value": "2023-06-01"}]},
        "sendBody": True,
        "specifyBody": "json",
        "jsonBody": "={{ JSON.stringify($json.ai_request) }}",
        "options": {"timeout": 60000},
    }, {"httpHeaderAuth": {"id": "REPLACE_ME", "name": "Anthropic API key (x-api-key)"}},
        retryOnFail=True, maxTries=3, waitBetweenTries=3000)


def sheets_append(name, sheet, x, y):
    return node(name, "n8n-nodes-base.googleSheets", 4.5, x, y, {
        "operation": "append",
        "documentId": {"__rl": True, "value": "REPLACE_WITH_SHEET_ID", "mode": "id"},
        "sheetName": {"__rl": True, "value": sheet, "mode": "name"},
        "columns": {"mappingMode": "autoMapInputData", "value": {}, "matchingColumns": [], "schema": []},
        "options": {},
    }, {"googleSheetsOAuth2Api": {"id": "REPLACE_ME", "name": "Google Sheets account"}})


def gmail_send(name, to, subject, message, x, y):
    return node(name, "n8n-nodes-base.gmail", 2.1, x, y, {
        "sendTo": to, "subject": subject, "emailType": "text", "message": message,
        "options": {"appendAttribution": False},
    }, {"gmailOAuth2": {"id": "REPLACE_ME", "name": "Gmail account"}}, webhookId=nid(name + "-hook"))


def if_true(name, left, x, y):
    return node(name, "n8n-nodes-base.if", 2, x, y, {
        "conditions": {
            "options": {"caseSensitive": True, "leftValue": "", "typeValidation": "loose"},
            "conditions": [{"id": nid(name + "-c"), "leftValue": left, "rightValue": "",
                            "operator": {"type": "boolean", "operation": "true", "singleValue": True}}],
            "combinator": "and",
        },
        "options": {},
    })


def links(pairs):
    conn = {}
    for src, dst, *idx in pairs:
        out = idx[0] if idx else 0
        main = conn.setdefault(src, {"main": []})["main"]
        while len(main) <= out:
            main.append([])
        main[out].append({"node": dst, "type": "main", "index": 0})
    return conn


def sticky(name, text, x, y, w=420, h=300, color=5):
    return node(name, "n8n-nodes-base.stickyNote", 1, x, y,
                {"content": text, "width": w, "height": h, "color": color})


def workflow(name, nodes, conn, tags):
    return {"name": name, "nodes": nodes, "connections": conn, "active": False,
            "settings": {"executionOrder": "v1"}, "pinData": {},
            "meta": {"templateCredsSetupCompleted": False},
            "tags": [{"name": t} for t in tags]}


# ------------------------------------------------------------------ 1. IT helpdesk triage
helpdesk = workflow("AI IT Helpdesk Ticket Triage", [
    sticky("About", "## AI IT Helpdesk Triage\nA ticket form posts here. Claude sorts it by "
           "category and priority and writes a first reply. Every ticket is logged to Google "
           "Sheets, the requester gets a reply with a ticket ID, and urgent or high tickets "
           "alert the IT team at once.\n\nSet up: add 3 credentials (Anthropic header key, "
           "Google Sheets, Gmail) and your Sheet ID.", -60, -360, 520, 280),
    node("New Ticket", "n8n-nodes-base.webhook", 2, 0, 0,
         {"httpMethod": "POST", "path": "it-ticket", "responseMode": "responseNode", "options": {}},
         webhookId=nid("it-ticket-hook")),
    code("Validate Ticket", "helpdesk_validate.js", 220, 0),
    claude("Claude: Triage Ticket", 440, 0),
    code("Parse AI Triage", "helpdesk_parse.js", 660, 0),
    sheets_append("Log to Tickets Sheet", "Tickets", 900, -200),
    gmail_send("Reply to Requester", "={{ $json.email }}",
               "=[{{ $json.ticket_id }}] We got your IT request: {{ $json.subject }}",
               "=Hi {{ $json.name }},\n\n{{ $json.reply || 'Thanks for reporting this. The IT team will look into it.' }}"
               "\n\n{{ $json.first_steps.length ? 'You can try this now:\\n- ' + $json.first_steps.join('\\n- ') : '' }}"
               "\n\nYour ticket ID is {{ $json.ticket_id }} (priority: {{ $json.priority }}). "
               "Reply to this email to add details.\n\nIT Support", 900, 0),
    if_true("Urgent or High?", "={{ ['urgent','high'].includes($json.priority) || $json.needs_human }}", 900, 200),
    gmail_send("Alert IT Team", "it-team@example.com",
               "=[{{ $json.priority.toUpperCase() }}] {{ $json.ticket_id }} {{ $json.category }}: {{ $json.summary }}",
               "=From: {{ $json.name }} ({{ $json.department }}) <{{ $json.email }}>\n"
               "Asset: {{ $json.asset_tag || 'n/a' }}\nAI status: {{ $json.ai_status }}\n\n"
               "{{ $json.description }}", 1140, 180),
    node("Send Ticket ID", "n8n-nodes-base.respondToWebhook", 1.1, 900, 400,
         {"respondWith": "json",
          "responseBody": "={{ JSON.stringify({ ticket_id: $json.ticket_id, category: $json.category, "
                          "priority: $json.priority, message: 'Ticket received' }) }}",
          "options": {"responseCode": 201}}),
], links([
    ("New Ticket", "Validate Ticket"), ("Validate Ticket", "Claude: Triage Ticket"),
    ("Claude: Triage Ticket", "Parse AI Triage"),
    ("Parse AI Triage", "Log to Tickets Sheet"), ("Parse AI Triage", "Reply to Requester"),
    ("Parse AI Triage", "Urgent or High?"), ("Parse AI Triage", "Send Ticket ID"),
    ("Urgent or High?", "Alert IT Team", 0),
]), ["IT", "AI", "helpdesk"])

# ------------------------------------------------------------------ 2. invoice extraction
invoices = workflow("AI Invoice Data Extractor", [
    sticky("About", "## AI Invoice Data Extractor\nWatches Gmail for invoice PDFs, reads the text, "
           "and has Claude pull out vendor, number, dates, totals and line items. The maths is "
           "checked in code, every invoice is logged to Google Sheets, and anything that does not "
           "add up or is overdue is sent to Accounts for review.\n\nSet up: Gmail, Google Sheets and "
           "Anthropic credentials, plus your Sheet ID.", -60, -380, 540, 300),
    node("New Invoice Email", "n8n-nodes-base.gmailTrigger", 1.2, 0, 0, {
        "pollTimes": {"item": [{"mode": "everyMinute"}]},
        "simple": False,
        "filters": {"q": "has:attachment filename:pdf subject:invoice is:unread"},
        "options": {"downloadAttachments": True},
    }, {"gmailOAuth2": {"id": "REPLACE_ME", "name": "Gmail account"}}),
    node("Read PDF Text", "n8n-nodes-base.extractFromFile", 1, 220, 0,
         {"operation": "pdf", "binaryPropertyName": "attachment_0", "options": {}}),
    code("Build Extraction Prompt", "invoice_prompt.js", 440, 0),
    claude("Claude: Extract Fields", 660, 0),
    code("Check Invoice", "invoice_validate.js", 880, 0),
    sheets_append("Log to Invoices Sheet", "Invoices", 1120, -120),
    if_true("Needs Review?", "={{ $json.needs_review }}", 1120, 120),
    gmail_send("Ask Accounts to Review", "accounts@example.com",
               "=Invoice needs review: {{ $json.vendor || 'Unknown vendor' }} {{ $json.invoice_number }}",
               "=An invoice was logged but needs a human check.\n\nVendor: {{ $json.vendor }}\n"
               "Invoice: {{ $json.invoice_number }}  Date: {{ $json.invoice_date }}  Due: {{ $json.due_date }}\n"
               "Total: {{ $json.currency }} {{ $json.total }}\n\nIssues: {{ $json.issues }}\n\n"
               "Original email: {{ $json.email_subject }} from {{ $json.from }}", 1360, 100),
], links([
    ("New Invoice Email", "Read PDF Text"), ("Read PDF Text", "Build Extraction Prompt"),
    ("Build Extraction Prompt", "Claude: Extract Fields"), ("Claude: Extract Fields", "Check Invoice"),
    ("Check Invoice", "Log to Invoices Sheet"), ("Check Invoice", "Needs Review?"),
    ("Needs Review?", "Ask Accounts to Review", 0),
]), ["finance", "AI", "documents"])

if __name__ == "__main__":
    out = HERE / "workflows"
    out.mkdir(exist_ok=True)
    for fname, wf in (("it-helpdesk-triage.json", helpdesk), ("invoice-extractor.json", invoices)):
        (out / fname).write_text(json.dumps(wf, indent=2) + "\n")
        print("wrote", out / fname, f"({len(wf['nodes'])} nodes)")
