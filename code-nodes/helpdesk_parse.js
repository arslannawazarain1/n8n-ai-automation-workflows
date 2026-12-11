// n8n Code node "Parse AI Triage" (mode: Run Once for All Items)
// Reads Claude's JSON answer and falls back to safe defaults if the reply is unusable,
// so a bad AI answer never loses a ticket: it just goes to a human.
const CATEGORIES = ['Hardware', 'Software', 'Network', 'Account & Access', 'Email', 'Printer', 'Other'];
const PRIORITIES = ['urgent', 'high', 'normal', 'low'];
const tickets = $('Validate Ticket').all();

return $input.all().map((item, i) => {
  const { ai_request, ...ticket } = tickets[i].json;
  let ai = {};
  try {
    const text = item.json.content?.[0]?.text ?? '';
    ai = JSON.parse(text.slice(text.indexOf('{'), text.lastIndexOf('}') + 1));
  } catch (e) {
    ai = {};
  }
  const ok = CATEGORIES.includes(ai.category) && PRIORITIES.includes(ai.priority);
  return {
    json: {
      ...ticket,
      category: ok ? ai.category : 'Other',
      priority: ok ? ai.priority : 'normal',
      summary: String(ai.summary ?? ticket.subject).slice(0, 200),
      first_steps: Array.isArray(ai.first_steps) ? ai.first_steps.slice(0, 4) : [],
      reply: String(ai.reply ?? '').trim(),
      needs_human: !ok || ai.needs_human === true,
      ai_status: ok ? 'classified' : 'fallback',
      status: 'Open',
    },
  };
});
