// Tiny stand-in for the Anthropic API, used only to run the workflows end to end in tests.
// Answers like Claude would, picking category/priority from keywords.
const http = require('http');
http.createServer((req, res) => {
  let body = '';
  req.on('data', (c) => (body += c));
  req.on('end', () => {
    const msg = JSON.parse(body || '{}').messages?.[0]?.content ?? '';
    const t = msg.toLowerCase();
    const answer = t.includes('invoice') || t.includes('subtotal')
      ? { vendor: 'Northgate Traders', invoice_number: 'NT-1042', invoice_date: '2026-12-01', due_date: '2026-12-31',
          currency: 'PKR', subtotal: 12000, tax: 2160, total: 14160, line_items: [{ description: 'A4 paper', qty: 20, unit_price: 600, amount: 12000 }] }
      : { category: t.includes('vpn') || t.includes('internet') ? 'Network' : 'Printer',
          priority: t.includes('whole office') ? 'urgent' : 'normal',
          summary: 'Mock triage', first_steps: ['Restart the device'], reply: 'Thanks, we are looking into it.', needs_human: false };
    res.writeHead(200, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify({ content: [{ type: 'text', text: JSON.stringify(answer) }] }));
  });
}).listen(8787, () => console.log('mock Anthropic API on :8787'));
