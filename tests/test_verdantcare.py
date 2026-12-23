import os
import sys
import tempfile
from datetime import date, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import logic
import store

passed = 0


def check(name, cond):
    global passed
    assert cond, name
    passed += 1
    print("ok -", name)


# Discovery: 12 questions, hypothesis first, readiness needs all + talk time.
check("12 discovery questions", len(logic.DISCOVERY_QUESTIONS) == 12)
check("hypothesis comes first", logic.DISCOVERY_QUESTIONS[0][0] == "hypothesis")
full = {k: "answered" for k, _ in logic.DISCOVERY_QUESTIONS}
check("full discovery is ready", logic.discovery_state(full, 72)["ready_for_proposal"])
check("low client talk blocks proposal",
      not logic.discovery_state(full, 40)["ready_for_proposal"])
partial = dict(full)
del partial["next_step"]
check("no booked next step blocks proposal",
      not logic.discovery_state(partial, 72)["ready_for_proposal"])

# Problem cost: staff time plus replacements, do-nothing number.
cost = logic.problem_cost(6, 28, 14, 45)
check("monthly staff cost", cost["monthly_staff_cost"] == 168)
check("yearly do-nothing cost", cost["yearly_cost"] == 168 * 12 + 14 * 45)
try:
    logic.problem_cost(-1, 28, 14, 45)
    check("negative cost rejected", False)
except ValueError:
    check("negative cost rejected", True)

# Three tiers, bonus not discount, recommendation by size.
check("three monthly tiers", len(logic.TIERS) == 3)
check("every tier has a bonus and exclusions",
      all(t["bonus"] and t["not_included"] for t in logic.TIERS.values()))
check("small office gets essential", logic.recommend_tier(12, 1) == "essential")
check("mid office gets growth", logic.recommend_tier(34, 2) == "growth")
check("large office gets premium", logic.recommend_tier(90, 4) == "premium")

# Late client inputs move delivery by the same days.
adj, late = logic.adjusted_delivery(date(2027, 1, 20), date(2027, 1, 10), date(2027, 1, 14))
check("late input moves delivery", late == 4 and adj == date(2027, 1, 24))
adj, late = logic.adjusted_delivery(date(2027, 1, 20), date(2027, 1, 10), date(2027, 1, 9))
check("early input keeps delivery", late == 0 and adj == date(2027, 1, 20))

# Contract: all 8 parts, exclusions, ownership after full payment.
text = logic.build_contract("Northgate Dental", "growth", 1800, 600,
                            date(2026, 12, 30), date(2027, 1, 13), date(2027, 1, 2))
for part in ["1. Parties", "2. Scope", "Not included", "3. Timeline", "4. Payment",
             "Deposit $600", "Balance $1200", "5. Revisions", "6. Ownership",
             "after full", "portfolio", "7. Ending the contract", "8. Signatures"]:
    check(f"contract contains {part!r}", part in text)
try:
    logic.build_contract("X", "growth", 1800, 1800,
                         date(2026, 12, 30), date(2027, 1, 13), date(2027, 1, 2))
    check("deposit equal to price rejected", False)
except ValueError:
    check("deposit equal to price rejected", True)
try:
    logic.build_contract("X", "growth", 1800, 600,
                         date(2027, 1, 13), date(2026, 12, 30), date(2027, 1, 2))
    check("delivery before start rejected", False)
except ValueError:
    check("delivery before start rejected", True)

# Invoices: approval fields, reminder ladder, late fee, pause rule.
client = {"approver": "Dana", "payer": "Sam", "payment_run_day": 15}
inv = {"po_number": "ND-100", "amount": 399, "due_date": "2027-01-15",
       "work_summary": "Growth plan, January"}
check("complete invoice is approval-ready", logic.approval_missing(client, inv) == [])
check("missing PO is flagged",
      logic.approval_missing(client, {**inv, "po_number": ""}) == ["po_number"])
sched = logic.reminder_schedule(date(2027, 1, 15))
check("reminder ladder offsets", [r["offset"] for r in sched] == [-3, 0, 7, 14, 30])
st = logic.invoice_state(399, date(2027, 1, 1), date(2027, 1, 17))
check("16 days late pauses new work", st["status"] == "overdue, pause new work" and st["days_late"] == 16)
check("late fee accrues", st["late_fee"] > 0)
check("paid invoice is closed",
      logic.invoice_state(399, date(2027, 1, 1), date(2027, 2, 1), 399)["status"] == "paid")

# Revisions: two included, extras priced in advance.
check("two rounds included free", logic.revision_quote(2)["extra_cost"] == 0)
check("third round is priced", logic.revision_quote(3)["extra_cost"] == 35)

# Case study: problem, mechanism, result. No invented result.
study = logic.case_study("Northgate Dental", 2646, "Weekly care visits.")
check("case study has the three parts",
      all(study[k] for k in ("problem", "mechanism", "result")))
check("unmeasured result says so", "Measured after" in study["result"])

# Store: seeds three demo clients, payment marking works.
tmp = tempfile.mktemp(suffix=".db")
conn = store.init_db(tmp)
clients = store.list_clients(conn)
check("three demo clients seeded", len(clients) == 3)
inv_id = store.client_invoices(conn, 3)[0]["id"]
store.mark_paid(conn, inv_id)
check("mark paid clears balance",
      store.client_invoices(conn, 3)[0]["paid_amount"] > 0)
new_id = store.add_client(conn, "Test Co", "Jo", 10, 1)
check("new client starts in discovery",
      store.get_client(conn, new_id)["stage"] == "discovery")

# Web flow: dashboard and a client page render with the key sections.
os.chdir(os.path.join(os.path.dirname(__file__), ".."))
import app as webapp

webapp.conn = store.init_db(tempfile.mktemp(suffix=".db"))
client = webapp.app.test_client()
home = client.get("/").get_data(as_text=True)
check("dashboard lists demo clients", "Northgate Dental" in home and "Brightpath Clinic" in home)
page = client.get("/client/2").get_data(as_text=True)
for marker in ["Discovery call", "Agreement (8 parts)", "Not included",
               "Invoices and payment system", "One-page case study",
               "delivery moved"]:
    check(f"client page shows {marker!r}", marker in page)
check("unknown client is 404", client.get("/client/999").status_code == 404)

print(f"\n{passed} tests passed")
