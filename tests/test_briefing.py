"""Daily briefing: yesterday's numbers, today's to-do list, once-a-day popup.

Run:  venv/bin/python -m unittest discover -s tests -v
"""
import unittest
from datetime import date, timedelta

# Same module name unittest discovery uses, so both files share one app and one test database.
try:
    from test_sales_flow import APP, db, q1, make_user, make_product, Base
except ImportError:
    from tests.test_sales_flow import APP, db, q1, make_user, make_product, Base

TODAY = date.today()
YDAY = (TODAY - timedelta(days=1)).isoformat()


def seed():
    """One sale yesterday, an overdue credit sale, an open quote, a product running out,
    and a repaired phone waiting for collection — all in branch 1."""
    pid = make_product('Briefing Test Phone X')
    with db() as c:
        c.execute("DELETE FROM documents WHERE doc_number LIKE 'BRF-%'")
        cust = c.execute("INSERT INTO customers (name, phone) VALUES ('Halima Briefing', '0711000999')").lastrowid
        uid = c.execute("SELECT id FROM users WHERE username='admin'").fetchone()[0]

        def doc(num, dtype, when, total, status='paid', paid=None, due=None, batch=None):
            return c.execute("""INSERT INTO documents (doc_number, doc_type, branch_id, customer_id, created_by,
                                   created_at, total, subtotal, payment_status, amount_paid, credit_due_date, batch_id)
                                VALUES (?,?,1,?,?,?,?,?,?,?,?,?)""",
                             (num, dtype, cust, uid, when + ' 10:00:00', total, total, status,
                              total if paid is None else paid, due, batch)).lastrowid

        inv = doc('BRF-INV-1', 'invoice', YDAY, 2_400_000)
        c.execute("INSERT INTO document_items (document_id, product_id, description, quantity, unit_price, line_total) "
                  "VALUES (?,?,?,2,1200000,2400000)", (inv, pid, 'Briefing Test Phone X\nBlack, 128GB'))
        c.execute("INSERT INTO payments (document_id, amount, payment_date, payment_method, recorded_by) "
                  "VALUES (?,?,?,?,?)", (inv, 2_400_000, YDAY, 'mpesa', uid))
        doc('BRF-INV-2', 'invoice', (TODAY - timedelta(days=20)).isoformat(), 900_000,
            status='credit', paid=0, due=(TODAY - timedelta(days=5)).isoformat())
        doc('BRF-PRO-1', 'proforma', YDAY, 5_000_000)
        c.execute("UPDATE product_stock SET quantity=0 WHERE product_id=?", (pid,))
        c.execute("""INSERT INTO repair_jobs (job_number, branch_id, customer_id, device_make, device_model,
                        problem, status, created_by) VALUES ('BRF-R1', 1, ?, 'Apple', 'iPhone 12', 'Screen', 'ready', ?)""",
                  (cust, uid))
    return pid


class DailyBriefing(Base):
    @classmethod
    def setUpClass(cls):
        seed()

    def test_numbers_and_todo_for_owner(self):
        self.login()
        html = self.c.get('/briefing/').get_data(as_text=True)
        self.assertIn('TZS 2,400,000', html)                       # yesterday's sales
        self.assertIn('Briefing Test Phone X', html)                # best seller, name only
        self.assertNotIn('Black, 128GB', html)                      # …not its spec lines
        self.assertIn('overdue debt', html)
        self.assertIn('Halima Briefing', html)
        self.assertIn('Follow up 1 quote', html)
        self.assertIn('Restock', html)
        self.assertIn('waiting for collection', html)
        self.assertIn('By branch', html)                            # owner sees every branch

    def test_staff_without_money_permission_sees_counts_only(self):
        make_user('brief_staff', role='staff', branch_id=1, perms=('create_documents',))
        self.login('brief_staff', 'pw123456')
        html = self.c.get('/briefing/popup').get_data(as_text=True)
        self.assertNotIn('TZS 2,400,000', html)
        self.assertIn('1 sale', html)
        self.assertNotIn('By branch', html)

    def test_popup_once_a_day(self):
        make_user('brief_once', role='staff', branch_id=1)
        self.login('brief_once', 'pw123456')
        self.c.post('/whats-new/seen')
        page = self.c.get('/customers/', follow_redirects=True).get_data(as_text=True)
        self.assertIn('id="brief-modal"', page)                    # first visit today: popup
        self.c.post('/briefing/seen')
        self.assertEqual(q1("SELECT briefing_seen FROM users WHERE username='brief_once'")['briefing_seen'],
                         TODAY.isoformat())
        page = self.c.get('/customers/', follow_redirects=True).get_data(as_text=True)
        self.assertNotIn('id="brief-modal"', page)


if __name__ == '__main__':
    unittest.main()
