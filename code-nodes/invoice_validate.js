// n8n Code node "Check Invoice" (mode: Run Once for All Items)
// Parses the fields Claude extracted and checks the maths before anything reaches the sheet.
const emails = $('New Invoice Email').all();

return $input.all().map((item, i) => {
  const mail = emails[i]?.json ?? {};
  let d = {};
  try {
    const text = item.json.content?.[0]?.text ?? '';
    d = JSON.parse(text.slice(text.indexOf('{'), text.lastIndexOf('}') + 1));
  } catch (e) {
    d = {};
  }
  const num = (v) => (v === null || v === undefined || v === '' ? null : Number(String(v).replace(/[^0-9.-]/g, '')));
  const subtotal = num(d.subtotal), tax = num(d.tax) ?? 0, total = num(d.total);
  const lines = Array.isArray(d.line_items) ? d.line_items : [];
  const lineSum = lines.reduce((s, l) => s + (num(l.amount) ?? 0), 0);

  const issues = [];
  if (!d.vendor) issues.push('Vendor not found');
  if (!d.invoice_number) issues.push('Invoice number not found');
  if (total === null || Number.isNaN(total)) issues.push('Total not found');
  if (subtotal !== null && total !== null && Math.abs(subtotal + tax - total) > 1)
    issues.push(`Subtotal + tax (${subtotal + tax}) does not equal total (${total})`);
  if (lines.length && subtotal !== null && Math.abs(lineSum - subtotal) > 1)
    issues.push(`Line items add up to ${lineSum}, not ${subtotal}`);

  let dueInDays = null;
  if (d.due_date && !Number.isNaN(Date.parse(d.due_date))) {
    dueInDays = Math.ceil((Date.parse(d.due_date) - Date.now()) / 86400000);
    if (dueInDays < 0) issues.push(`Overdue by ${-dueInDays} days`);
  }

  return {
    json: {
      received_at: new Date().toISOString(),
      from: mail.from?.value?.[0]?.address ?? mail.from ?? '',
      email_subject: mail.subject ?? '',
      vendor: d.vendor ?? '',
      invoice_number: d.invoice_number ?? '',
      invoice_date: d.invoice_date ?? '',
      due_date: d.due_date ?? '',
      currency: d.currency ?? '',
      subtotal, tax, total,
      line_count: lines.length,
      due_in_days: dueInDays,
      needs_review: issues.length > 0,
      issues: issues.join('; '),
      status: issues.length ? 'Needs review' : 'Ready to pay',
    },
  };
});
