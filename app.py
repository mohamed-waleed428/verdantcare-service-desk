"""VerdantCare service desk: discovery, agreement, tiers, invoices.

Run: python app.py  then open http://127.0.0.1:5000
"""
import json
from datetime import date

from flask import Flask, redirect, render_template_string, request, url_for

import logic
import store

app = Flask(__name__)
conn = store.init_db()

CSS = """
body{font-family:Georgia,serif;background:#f4f6f0;color:#22301f;margin:0}
header{background:#2e5233;color:#fff;padding:22px 36px}
header h1{margin:0;font-size:30px} header p{margin:4px 0 0;opacity:.85}
main{max-width:1080px;margin:26px auto;padding:0 20px}
.card{background:#fff;border:1px solid #d9e2d2;border-radius:10px;padding:18px 22px;margin-bottom:18px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:18px}
h2{margin-top:0;color:#2e5233} .tag{background:#e3edda;border-radius:20px;padding:2px 10px;font-size:13px}
.big{font-size:26px;font-weight:bold;color:#2e5233}
table{width:100%;border-collapse:collapse} td,th{padding:7px 8px;border-bottom:1px solid #e6ebdf;text-align:left}
pre{background:#f7f9f3;border:1px solid #d9e2d2;padding:14px;white-space:pre-wrap;font-size:13px}
a{color:#2e5233} button{background:#2e5233;color:#fff;border:0;border-radius:6px;padding:7px 14px;cursor:pointer}
input{padding:7px;border:1px solid #c4d2ba;border-radius:6px;margin-right:6px}
.warn{color:#9c3d1e;font-weight:bold} .ok{color:#2e7d32;font-weight:bold}
"""

PAGE = """<!doctype html><title>VerdantCare Service Desk</title><style>{{css}}</style>
<header><h1>VerdantCare Office Plants</h1>
<p>Discovery, agreement, monthly care and payment, all in one place.</p></header>
<main>{{body|safe}}</main>"""


def money(n):
    return f"${n:,.0f}"


@app.route("/")
def index():
    cards = []
    for c in store.list_clients(conn):
        cost = logic.problem_cost(c["hours_lost"] or 0, c["staff_hour_cost"] or 0,
                                  c["plants_replaced"] or 0, c["plant_cost"] or 0)
        overdue = [i for i in store.client_invoices(conn, c["id"])
                   if logic.invoice_state(i["amount"], date.fromisoformat(i["due_date"]),
                                          date.today(), i["paid_amount"])["status"]
                   not in ("paid", "open")]
        flag = f'<p class="warn">{len(overdue)} invoice needs chasing</p>' if overdue else ""
        cards.append(f"""<div class="card"><h2><a href="/client/{c['id']}">{c['name']}</a>
          <span class="tag">{c['stage']}</span></h2>
          <p>{c['plants']} plants, {c['floors']} floor(s). Contact: {c['contact']}.</p>
          <p>Problem cost today: <span class="big">{money(cost['yearly_cost'])}/year</span></p>
          {flag}</div>""")
    body = f"""<div class="grid">{''.join(cards)}</div>
    <div class="card"><h2>New client</h2>
    <form method="post" action="/add">
      <input name="name" placeholder="Business name" required>
      <input name="contact" placeholder="Contact person" required>
      <input name="plants" type="number" min="1" placeholder="Plants" required>
      <input name="floors" type="number" min="1" placeholder="Floors" required>
      <button>Add, start discovery</button></form></div>"""
    return render_template_string(PAGE, css=CSS, body=body)


@app.route("/add", methods=["POST"])
def add():
    cid = store.add_client(conn, request.form["name"], request.form["contact"],
                           int(request.form["plants"]), int(request.form["floors"]))
    return redirect(url_for("client", client_id=cid))


@app.route("/pay/<int:invoice_id>", methods=["POST"])
def pay(invoice_id):
    store.mark_paid(conn, invoice_id)
    return redirect(request.referrer or url_for("index"))


@app.route("/client/<int:client_id>")
def client(client_id):
    c = store.get_client(conn, client_id)
    if c is None:
        return "Client not found", 404
    answers = json.loads(c["answers"] or "{}")
    disc = logic.discovery_state(answers, c["client_talk_pct"] or 0)
    cost = logic.problem_cost(c["hours_lost"] or 0, c["staff_hour_cost"] or 0,
                              c["plants_replaced"] or 0, c["plant_cost"] or 0)
    tier_key = c["tier"] or logic.recommend_tier(c["plants"], c["floors"])
    tier = logic.TIERS[tier_key]

    q_rows = "".join(
        f"<tr><td>{q}</td><td>{answers.get(k, '<em>not asked yet</em>')}</td></tr>"
        for k, q in logic.DISCOVERY_QUESTIONS)
    ready = ('<span class="ok">Ready for proposal: cost is quantified and the '
             'next step is booked.</span>' if disc["ready_for_proposal"] else
             f'<span class="warn">Not ready yet. Missing: {", ".join(disc["missing"]) or "client talk time under 60%"}.</span>')

    tier_cards = "".join(
        f"""<div class="card"><h2>{t['name']} {'(recommended)' if k == tier_key else ''}</h2>
        <p class="big">{money(t['monthly'])}/month</p>
        <p>Included: {'; '.join(t['included'])}.</p>
        <p>Not included: {'; '.join(t['not_included'])}.</p>
        <p>Bonus: {t['bonus']}.</p></div>"""
        for k, t in logic.TIERS.items())

    contract_html = ""
    if c["install_price"] and c["start"]:
        contract = logic.build_contract(
            c["name"], tier_key, c["install_price"], c["deposit"],
            date.fromisoformat(c["start"]), date.fromisoformat(c["delivery"]),
            date.fromisoformat(c["input_due"]))
        contract_html = f"<div class='card'><h2>Agreement (8 parts)</h2><pre>{contract}</pre></div>"
        if c["input_received"]:
            adj, late = logic.adjusted_delivery(
                date.fromisoformat(c["delivery"]), date.fromisoformat(c["input_due"]),
                date.fromisoformat(c["input_received"]))
            if late:
                contract_html += (f"<div class='card'><p>Client access arrived {late} days late, "
                                  f"so delivery moved to <b>{adj}</b>, exactly as the "
                                  f"agreement says.</p></div>")

    inv_rows = []
    for i in store.client_invoices(conn, client_id):
        due = date.fromisoformat(i["due_date"])
        st = logic.invoice_state(i["amount"], due, date.today(), i["paid_amount"])
        missing = logic.approval_missing(dict(c), dict(i))
        reminders = ", ".join(f"{r['label']} ({r['date']})"
                              for r in logic.reminder_schedule(due))
        pay_btn = (f'<form method="post" action="/pay/{i["id"]}">'
                   f'<button>Mark paid</button></form>') if st["balance"] > 0 else ""
        inv_rows.append(f"""<tr><td>{i['number']}<br><small>{i['work_summary']}</small></td>
          <td>{money(i['amount'])}<br><small>due {due}, PO {i['po_number'] or 'missing'}</small></td>
          <td>{st['status']}<br><small>balance {money(st['balance'])}"""
          + (f", late fee ${st['late_fee']:.2f}" if st['late_fee'] else "") + f"""</small></td>
          <td><small>{'Approval-ready' if not missing else 'Missing: ' + ', '.join(missing)}<br>
          Reminders: {reminders}</small></td><td>{pay_btn}</td></tr>""")
    invoices_html = f"""<div class="card"><h2>Invoices and payment system</h2>
      <p>Approver: {c['approver'] or 'not recorded'}. Payer: {c['payer'] or 'not recorded'}.
      Payments run on day {c['payment_run_day'] or '?'} of the month. Reminders and late
      terms are set once, in advance, so chasing is a system and not a nicer email.</p>
      <table><tr><th>Invoice</th><th>Amount</th><th>Status</th><th>Approval and reminders</th><th></th></tr>
      {''.join(inv_rows) or '<tr><td colspan=5>No invoices yet. Deposit comes before work starts.</td></tr>'}
      </table></div>"""

    rev = logic.revision_quote(c["rounds_used"] or 0)
    study = logic.case_study(
        c["name"], cost["yearly_cost"],
        f"Discovery call with a costed problem, an 8-part written agreement, the "
        f"{tier['name']} plan at {money(tier['monthly'])} a month with a bonus instead "
        f"of a discount, and invoices the payer can approve without questions.",
        c["measured_result"])

    body = f"""<p><a href="/">All clients</a></p>
    <div class="card"><h2>{c['name']} <span class="tag">{c['stage']}</span></h2>
      <p>Doing nothing costs about <span class="big">{money(cost['yearly_cost'])}</span>
      over the next 12 months ({money(cost['monthly_staff_cost'])} a month in staff time
      plus plant replacements). The {tier['name']} plan is {money(tier['monthly'])} a month.</p>
      <p>Layout changes: {c['rounds_used'] or 0} round(s) used of {rev['included']} included"""
    if rev["extra_rounds"]:
        body += f", extra rounds priced at {money(rev['extra_cost'])} and agreed in writing first"
    body += f""".</p></div>
    <div class="card"><h2>Discovery call ({disc['answered']} of {disc['total']} answered,
      client talked {c['client_talk_pct'] or 0}% of the time)</h2>
      <p>{ready}</p><table>{q_rows}</table></div>
    <div class="grid">{tier_cards}</div>
    {contract_html}{invoices_html}
    <div class="card"><h2>One-page case study</h2>
      <p><b>Problem.</b> {study['problem']}</p>
      <p><b>Mechanism.</b> {study['mechanism']}</p>
      <p><b>Result.</b> {study['result']}</p></div>"""
    return render_template_string(PAGE, css=CSS, body=body)


if __name__ == "__main__":
    app.run(debug=True)
