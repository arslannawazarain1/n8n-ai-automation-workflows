// Runs the n8n Code-node scripts outside n8n with fake inputs (node --test).
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const path = require('path');

function runNode(file, items, refs = {}) {
  const src = fs.readFileSync(path.join(__dirname, '..', 'code-nodes', file), 'utf8');
  const $input = { all: () => items.map((json) => ({ json })) };
  const $ = (name) => ({ all: () => (refs[name] || []).map((json) => ({ json })) });
  return new Function('$input', '$', src)($input, $).map((i) => i.json);
}
const claudeReply = (obj) => ({ content: [{ type: 'text', text: typeof obj === 'string' ? obj : JSON.stringify(obj) }] });

test('helpdesk: cleans the form and builds the Claude request', () => {
  const [t] = runNode('helpdesk_validate.js', [{ body: {
    name: '  Sara  Khan ', email: 'sara@example.com', department: 'Accounts',
    subject: 'Printer   not printing', description: 'The 2nd floor printer shows offline.' } }]);
  assert.equal(t.name, 'Sara Khan');
  assert.equal(t.subject, 'Printer not printing');
  assert.match(t.ticket_id, /^IT-\d{8}-[A-Z0-9]{4}$/);
  assert.equal(t.ai_request.model, 'claude-haiku-5-5');
  assert.match(t.ai_request.messages[0].content, /2nd floor printer/);
});

test('helpdesk: rejects a ticket with missing fields or a bad email', () => {
  assert.throws(() => runNode('helpdesk_validate.js', [{ body: { name: 'A', email: 'a@b.co', subject: 'x' } }]), /description/);
  assert.throws(() => runNode('helpdesk_validate.js', [{ body: { name: 'A', email: 'nope', subject: 'x', description: 'y' } }]), /Invalid email/);
});

test('helpdesk: uses the AI triage when it is valid', () => {
  const ticket = { ticket_id: 'IT-1', subject: 'VPN down', ai_request: {} };
  const [r] = runNode('helpdesk_parse.js', [claudeReply('Sure! ' + JSON.stringify({
    category: 'Network', priority: 'urgent', summary: 'VPN down for whole office',
    first_steps: ['Restart router'], reply: 'We are on it.', needs_human: false }))],
  { 'Validate Ticket': [ticket] });
  assert.equal(r.category, 'Network');
  assert.equal(r.priority, 'urgent');
  assert.equal(r.ai_status, 'classified');
  assert.equal(r.ai_request, undefined, 'request body is not logged to the sheet');
});

test('helpdesk: a broken AI answer still keeps the ticket and flags a human', () => {
  const [r] = runNode('helpdesk_parse.js', [claudeReply('I cannot help with that')],
    { 'Validate Ticket': [{ ticket_id: 'IT-2', subject: 'Laptop slow' }] });
  assert.equal(r.category, 'Other');
  assert.equal(r.priority, 'normal');
  assert.equal(r.needs_human, true);
  assert.equal(r.summary, 'Laptop slow');
});

test('invoice: a correct invoice is ready to pay', () => {
  const [r] = runNode('invoice_validate.js', [claudeReply({
    vendor: 'Northgate Traders', invoice_number: 'INV-77', invoice_date: '2026-12-01', due_date: '2099-01-01',
    currency: 'PKR', subtotal: 1000, tax: 180, total: 1180,
    line_items: [{ description: 'Paper', qty: 10, unit_price: 100, amount: 1000 }] })],
  { 'New Invoice Email': [{ subject: 'Invoice INV-77', from: { value: [{ address: 'billing@example.com' }] } }] });
  assert.equal(r.needs_review, false);
  assert.equal(r.status, 'Ready to pay');
  assert.equal(r.from, 'billing@example.com');
});

test('invoice: wrong totals and a past due date go to review', () => {
  const [r] = runNode('invoice_validate.js', [claudeReply({
    vendor: 'X', invoice_number: '9', due_date: '2020-01-01', subtotal: 1000, tax: 180, total: 1300,
    line_items: [{ amount: 900 }] })], { 'New Invoice Email': [{}] });
  assert.equal(r.needs_review, true);
  assert.match(r.issues, /does not equal total/);
  assert.match(r.issues, /add up to 900/);
  assert.match(r.issues, /Overdue/);
});

test('workflow files are valid and every connection points at a real node', () => {
  for (const f of ['it-helpdesk-triage.json', 'invoice-extractor.json']) {
    const wf = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'workflows', f), 'utf8'));
    const names = new Set(wf.nodes.map((n) => n.name));
    for (const [src, { main }] of Object.entries(wf.connections)) {
      assert.ok(names.has(src), `${f}: unknown source ${src}`);
      for (const outs of main) for (const c of outs) assert.ok(names.has(c.node), `${f}: unknown target ${c.node}`);
    }
  }
});
