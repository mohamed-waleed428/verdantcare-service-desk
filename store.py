"""SQLite storage with three demo clients at different stages."""
import json
import sqlite3
from datetime import date, timedelta

DB = "verdantcare.db"


def connect(path=DB):
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(path=DB):
    conn = connect(path)
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS clients (
        id INTEGER PRIMARY KEY, name TEXT, contact TEXT,
        approver TEXT, payer TEXT, payment_run_day INTEGER,
        plants INTEGER, floors INTEGER, stage TEXT,
        answers TEXT, client_talk_pct INTEGER,
        hours_lost REAL, staff_hour_cost REAL,
        plants_replaced INTEGER, plant_cost REAL,
        tier TEXT, install_price REAL, deposit REAL,
        start TEXT, delivery TEXT, input_due TEXT, input_received TEXT,
        rounds_used INTEGER DEFAULT 0, measured_result TEXT
    );
    CREATE TABLE IF NOT EXISTS invoices (
        id INTEGER PRIMARY KEY, client_id INTEGER, number TEXT,
        amount REAL, due_date TEXT, paid_amount REAL DEFAULT 0,
        po_number TEXT, work_summary TEXT
    );
    """)
    if conn.execute("SELECT COUNT(*) c FROM clients").fetchone()["c"] == 0:
        seed(conn)
    conn.commit()
    return conn


def _answers(**kw):
    return json.dumps(kw)


def seed(conn):
    today = date.today()
    full = _answers(
        hypothesis="Close. Plants die because watering depends on whoever remembers.",
        trigger="Two client-facing plants died before a board visit.",
        today="Reception waters when they can. No schedule.",
        owner="Nobody officially.",
        cost="About 6 staff hours a month.",
        replacements="14 plants last year.",
        tried="A rota on paper. It lasted a month.",
        success="Reception never thinks about plants again.",
        measure="Zero dead plants in client areas, counted monthly.",
        approver="Office manager, Dana.",
        payer="Accounts, Sam. Payments run on the 15th.",
        next_step="Site visit booked Thursday 10:00.",
    )
    rows = [
        # Discovery finished, proposal ready.
        ("Northgate Dental", "Dana Ruiz", "Dana Ruiz (office manager)",
         "Sam Ortiz (accounts)", 15, 34, 2, "proposal ready", full, 72,
         6, 28, 14, 45, "growth", 1800, 600,
         today + timedelta(days=7), today + timedelta(days=21),
         today + timedelta(days=10), None, 0, None),
        # Contract signed, deposit paid, client input arrived 4 days late.
        ("Harbor Legal Group", "Marta Chen", "Marta Chen (partner)",
         "Priya Nair (finance)", 1, 58, 3, "installing", full, 68,
         9, 40, 22, 60, "growth", 2600, 900,
         today - timedelta(days=6), today + timedelta(days=8),
         today - timedelta(days=3), today + timedelta(days=1), 1, None),
        # Recurring client, invoice overdue, result already measured.
        ("Brightpath Clinic", "Omar Haddad", "Omar Haddad (clinic manager)",
         "Lena Brooks (accounts)", 28, 90, 4, "recurring", full, 75,
         12, 30, 30, 50, "premium", 3900, 1300,
         today - timedelta(days=70), today - timedelta(days=56),
         today - timedelta(days=63), today - timedelta(days=63), 2,
         "First 60 days: 1 plant lost instead of 5, staff time on plants down from 12 to 1 hour a month."),
    ]
    for r in rows:
        conn.execute(
            """INSERT INTO clients (name, contact, approver, payer, payment_run_day,
               plants, floors, stage, answers, client_talk_pct, hours_lost,
               staff_hour_cost, plants_replaced, plant_cost, tier, install_price,
               deposit, start, delivery, input_due, input_received, rounds_used,
               measured_result)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            r[:18] + tuple(d.isoformat() if isinstance(d, date) else d for d in r[18:22]) + r[22:],
        )
    invoices = [
        (2, "INV-1041", 1700, today + timedelta(days=9), 0, "HLG-2210",
         "Balance for plant installation, Harbor Legal Group, 3 floors"),
        (3, "INV-1036", 399, today - timedelta(days=16), 0, "BPC-0874",
         "Premium plan, Brightpath Clinic, monthly service"),
        (3, "INV-1031", 399, today - timedelta(days=46), 399, "BPC-0874",
         "Premium plan, Brightpath Clinic, monthly service"),
    ]
    for cid, num, amt, due, paid, po, summary in invoices:
        conn.execute(
            "INSERT INTO invoices (client_id, number, amount, due_date, paid_amount, po_number, work_summary)"
            " VALUES (?,?,?,?,?,?,?)",
            (cid, num, amt, due.isoformat(), paid, po, summary),
        )


def list_clients(conn):
    return conn.execute("SELECT * FROM clients ORDER BY id").fetchall()


def get_client(conn, client_id):
    return conn.execute("SELECT * FROM clients WHERE id=?", (client_id,)).fetchone()


def client_invoices(conn, client_id):
    return conn.execute(
        "SELECT * FROM invoices WHERE client_id=? ORDER BY due_date", (client_id,)
    ).fetchall()


def mark_paid(conn, invoice_id):
    conn.execute("UPDATE invoices SET paid_amount=amount WHERE id=?", (invoice_id,))
    conn.commit()


def add_client(conn, name, contact, plants, floors):
    cur = conn.execute(
        "INSERT INTO clients (name, contact, plants, floors, stage, answers, client_talk_pct)"
        " VALUES (?,?,?,?, 'discovery', '{}', 0)",
        (name, contact, plants, floors),
    )
    conn.commit()
    return cur.lastrowid
