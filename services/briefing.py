"""Daily briefing: what happened on the last day of trading, and what to do today.

Shown once a day as a popup (and any time at /briefing). Staff see their own branch;
the owner sees every branch. Money only shows to people allowed to see sale amounts.
Every number comes from the same tables the dashboard and reports read.
"""
from datetime import date, datetime, timedelta

from database import query_db

WEEKDAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']


def _branch_clause(branch_id, col='branch_id'):
    return (f" AND {col}=?", [branch_id]) if branch_id else ("", [])


def _last_trading_day(today, branch_id):
    """The most recent day before today with a sale — so Monday's briefing covers Saturday
    if the shop was closed on Sunday. Falls back to yesterday."""
    w, a = _branch_clause(branch_id)
    row = query_db(f"""SELECT DATE(MAX(created_at)) AS d FROM documents
                        WHERE doc_type='invoice' AND DATE(created_at) < ? {w}""",
                   [today.isoformat()] + a, one=True)
    if row and row['d']:
        d = date.fromisoformat(row['d'])
        if (today - d).days <= 7:        # a long-closed shop still reports "yesterday"
            return d
    return today - timedelta(days=1)


def _label(d, today):
    gap = (today - d).days
    nice = f"{WEEKDAYS[d.weekday()]} {d.day} {d.strftime('%b')}"
    return ('Yesterday, ' + nice) if gap == 1 else nice


def build(user, today=None):
    today = today or date.today()
    branch_id = None if user.is_admin else user.branch_id
    show_money = user.can('view_sales_amounts') or user.can('view_reports')
    show_profit = user.can('view_cost_price')
    w, a = _branch_clause(branch_id)
    wd, ad = _branch_clause(branch_id, 'd.branch_id')

    day = _last_trading_day(today, branch_id)
    D = day.isoformat()

    # ── The day's sales ──────────────────────────────────────────────────────
    sales = query_db(f"""SELECT COUNT(*) AS n, COALESCE(SUM(total),0) AS rev
                          FROM documents WHERE doc_type='invoice' AND DATE(created_at)=? {w}""",
                     [D] + a, one=True)
    # Usual day = average over the 7 days before, counting only days that had sales.
    usual = query_db(f"""SELECT AVG(rev) AS avg_rev, AVG(n) AS avg_n FROM (
                            SELECT DATE(created_at) AS d, SUM(total) AS rev, COUNT(*) AS n
                              FROM documents
                             WHERE doc_type='invoice'
                               AND DATE(created_at) BETWEEN DATE(?, '-7 days') AND DATE(?, '-1 day') {w}
                             GROUP BY d)""", [D, D] + a, one=True)
    avg_rev = (usual['avg_rev'] or 0) if usual else 0
    change = round((sales['rev'] - avg_rev) / avg_rev * 100) if avg_rev else None

    items = query_db(f"""SELECT COALESCE(p.model, di.description) AS name,
                                SUM(di.quantity) AS qty, SUM(di.line_total) AS rev,
                                SUM(CASE WHEN COALESCE(p.cost_price,0) > 0
                                         THEN di.line_total - di.quantity * p.cost_price ELSE 0 END) AS profit,
                                SUM(CASE WHEN COALESCE(p.cost_price,0) > 0 THEN 0 ELSE 1 END) AS no_cost
                           FROM document_items di
                           JOIN documents d ON d.id = di.document_id
                           LEFT JOIN products p ON p.id = di.product_id
                          WHERE d.doc_type='invoice' AND DATE(d.created_at)=? {wd}
                          GROUP BY COALESCE(CAST(di.product_id AS TEXT), di.description)
                          ORDER BY rev DESC""", [D] + ad)
    units_sold = sum(r['qty'] or 0 for r in items)
    profit = sum(r['profit'] or 0 for r in items)
    profit_complete = not any(r['no_cost'] for r in items)
    profit_known = any((r['no_cost'] or 0) < 1 or (r['profit'] or 0) for r in items)   # at least one line had a cost

    paid = query_db(f"""SELECT COALESCE(pm.payment_method,'cash') AS method, SUM(pm.amount) AS amt
                          FROM payments pm JOIN documents d ON d.id = pm.document_id
                         WHERE DATE(pm.payment_date)=? {wd}
                         GROUP BY method ORDER BY amt DESC""", [D] + ad)
    new_debt = query_db(f"""SELECT COUNT(*) AS n, COALESCE(SUM(total - amount_paid),0) AS owed
                              FROM documents WHERE doc_type='invoice'
                               AND payment_status IN ('credit','partial')
                               AND DATE(created_at)=? {w}""", [D] + a, one=True)
    quotes = query_db(f"""SELECT COUNT(*) AS n, COALESCE(SUM(total),0) AS val FROM documents d
                           WHERE d.doc_type='proforma' AND DATE(d.created_at)=? {wd}
                             AND (d.batch_id IS NULL OR NOT EXISTS (
                                  SELECT 1 FROM documents x WHERE x.batch_id=d.batch_id AND x.doc_type='invoice'))""",
                      [D] + ad, one=True)
    expenses = query_db(f"""SELECT COALESCE(SUM(amount),0) AS amt, COUNT(*) AS n FROM expenses
                             WHERE expense_date=? {w}""", [D] + a, one=True)
    returns = query_db(f"""SELECT COUNT(*) AS n, COALESCE(SUM(refund_amount),0) AS amt FROM returns
                            WHERE DATE(created_at)=? {w}""", [D] + a, one=True)

    branches = []
    if user.is_admin:
        branches = query_db("""SELECT b.name, COUNT(d.id) AS n, COALESCE(SUM(d.total),0) AS rev
                                 FROM branches b LEFT JOIN documents d
                                   ON d.branch_id=b.id AND d.doc_type='invoice' AND DATE(d.created_at)=?
                                GROUP BY b.id ORDER BY rev DESC""", [D])

    # ── Today's to-do list, most important first ─────────────────────────────
    todo = []
    T = today.isoformat()

    overdue = query_db(f"""SELECT d.id, d.doc_number, COALESCE(c.name, d.walkin_name, 'Customer') AS name,
                                  c.phone, d.total - d.amount_paid AS owed,
                                  CAST(julianday(?) - julianday(d.credit_due_date) AS INTEGER) AS days
                             FROM documents d LEFT JOIN customers c ON c.id=d.customer_id
                            WHERE d.doc_type='invoice' AND d.payment_status IN ('credit','partial')
                              AND d.credit_due_date IS NOT NULL AND d.credit_due_date < ? {wd}
                            ORDER BY owed DESC""", [T, T] + ad)
    if overdue:
        total = sum(r['owed'] for r in overdue)
        todo.append({
            'icon': 'bi-telephone-outbound', 'tone': 'danger', 'priority': 1,
            'title': f"Call {len(overdue)} customer{'s' if len(overdue) > 1 else ''} with overdue debt",
            'text': (f"TZS {total:,.0f} is past its due date. " if show_money else "") +
                    "Start with: " + ', '.join(
                        f"{r['name']}" + (f" (TZS {r['owed']:,.0f}, {r['days']}d late)" if show_money else f" ({r['days']}d late)")
                        for r in overdue[:3]),
            'link': ('credits.list', {}), 'link_text': 'Open debts',
        })

    due_today = query_db(f"""SELECT COUNT(*) AS n, COALESCE(SUM(total-amount_paid),0) AS owed
                               FROM documents WHERE doc_type='invoice'
                                AND payment_status IN ('credit','partial') AND credit_due_date=? {w}""",
                         [T] + a, one=True)
    if due_today['n']:
        todo.append({
            'icon': 'bi-calendar-event', 'tone': 'warning', 'priority': 2,
            'title': f"{due_today['n']} debt payment{'s' if due_today['n'] > 1 else ''} due today",
            'text': (f"TZS {due_today['owed']:,.0f} should come in today. " if show_money else "") +
                    "A friendly reminder in the morning gets paid faster.",
            'link': ('credits.list', {}), 'link_text': 'See who',
        })

    inst = query_db(f"""SELECT COUNT(*) AS n, COALESCE(SUM(fi.amount_due - fi.amount_paid),0) AS owed
                          FROM financing_installments fi JOIN financing_plans fp ON fp.id=fi.plan_id
                         WHERE fi.status != 'paid' AND fp.status='active' AND fi.due_date <= ?
                           {_branch_clause(branch_id, 'fp.branch_id')[0]}""",
                    [T] + _branch_clause(branch_id, 'fp.branch_id')[1], one=True)
    if inst and inst['n']:
        todo.append({
            'icon': 'bi-calendar-check', 'tone': 'warning', 'priority': 2,
            'title': f"{inst['n']} financing instalment{'s' if inst['n'] > 1 else ''} due or late",
            'text': (f"TZS {inst['owed']:,.0f} outstanding on instalment plans. " if show_money else "") +
                    "Follow up before it grows.",
            'link': ('financing.list', {}), 'link_text': 'Open financing',
        })

    open_quotes = query_db(f"""SELECT d.id, d.doc_number, d.total, COALESCE(c.name, d.walkin_name, 'Customer') AS name,
                                      DATE(d.created_at) AS made
                                 FROM documents d LEFT JOIN customers c ON c.id=d.customer_id
                                WHERE d.doc_type='proforma'
                                  AND DATE(d.created_at) BETWEEN DATE(?, '-7 days') AND DATE(?, '-1 day') {wd}
                                  AND (d.batch_id IS NULL OR NOT EXISTS (
                                       SELECT 1 FROM documents x WHERE x.batch_id=d.batch_id AND x.doc_type='invoice'))
                                ORDER BY d.total DESC""", [T, T] + ad)
    if open_quotes:
        val = sum(r['total'] for r in open_quotes)
        todo.append({
            'icon': 'bi-chat-dots', 'tone': 'primary', 'priority': 3,
            'title': f"Follow up {len(open_quotes)} quote{'s' if len(open_quotes) > 1 else ''} from this week",
            'text': (f"TZS {val:,.0f} in proformas not yet bought. " if show_money else "Proformas not yet bought. ") +
                    "Biggest: " + ', '.join(r['name'] for r in open_quotes[:3]) + ".",
            'link': ('documents.view', {'doc_id': open_quotes[0]['id']}), 'link_text': 'Open the biggest',
        })

    # Restock: sold in the last 14 days and now at/below its alert level where it matters.
    sb, sa = _branch_clause(branch_id, 'ps.branch_id')
    restock = query_db(f"""
        SELECT p.id, p.model, p.low_stock_alert,
               (SELECT COALESCE(SUM(ps.quantity),0) FROM product_stock ps WHERE ps.product_id=p.id {sb}) AS left_qty,
               (SELECT COALESCE(SUM(di.quantity),0) FROM document_items di JOIN documents d ON d.id=di.document_id
                 WHERE di.product_id=p.id AND d.doc_type='invoice'
                   AND DATE(d.created_at) >= DATE(?, '-14 days') {wd}) AS sold
          FROM products p
         WHERE p.is_active=1
        """, sa + [T] + ad)
    restock = sorted([r for r in restock if r['sold'] > 0 and r['left_qty'] <= (r['low_stock_alert'] or 3)],
                     key=lambda r: (r['left_qty'], -r['sold']))
    if restock:
        out = [r for r in restock if r['left_qty'] <= 0]
        todo.append({
            'icon': 'bi-box-seam', 'tone': 'danger' if out else 'warning', 'priority': 2 if out else 3,
            'title': (f"Restock {len(restock)} selling product{'s' if len(restock) > 1 else ''}"
                      + (f" — {len(out)} already out" if out else "")),
            'text': '; '.join(f"{r['model']}: sold {int(r['sold'])} in 14 days, {int(r['left_qty'])} left"
                              for r in restock[:3]) + '.',
            'link': ('stock.index', {}), 'link_text': 'Stock levels',
        })

    ready = query_db(f"""SELECT COUNT(*) AS n FROM repair_jobs WHERE status='ready' {w}""", a, one=True)
    if ready['n']:
        todo.append({
            'icon': 'bi-tools', 'tone': 'primary', 'priority': 3,
            'title': f"{ready['n']} repaired device{'s' if ready['n'] > 1 else ''} waiting for collection",
            'text': "Call the customers to come and pick them up — a happy collection is a chance to sell accessories.",
            'link': ('repairs.list', {}), 'link_text': 'Repair jobs',
        })

    if sales['n'] and branch_id:
        done = query_db("SELECT 1 FROM cash_reconciliations WHERE date=? AND branch_id=?", [D, branch_id], one=True)
        if not done:
            todo.append({
                'icon': 'bi-safe2', 'tone': 'warning', 'priority': 3,
                'title': f"Cash count for {_label(day, today).split(', ')[-1]} not done",
                'text': "Count the cash and mobile money and record it, so any difference is caught early.",
                'link': ('cash_recon.new', {}), 'link_text': 'Do it now',
            })

    if change is not None and change <= -30 and sales['n'] is not None:
        todo.append({
            'icon': 'bi-graph-down-arrow', 'tone': 'warning', 'priority': 4,
            'title': f"Sales were {abs(change)}% below a usual day",
            'text': "Follow up open quotes, message recent customers about new arrivals, and keep best sellers on display.",
            'link': ('campaigns.index', {}), 'link_text': 'WhatsApp campaign',
        })

    todo.sort(key=lambda t: t['priority'])

    if change is not None and change >= 20:
        mood = ('success', f"Great day — sales were {change}% above usual. Keep it going! 🎉")
    elif not sales['n']:
        mood = ('warning', "No sales were recorded that day. Let's make today count. 💪")
    elif not todo:
        mood = ('success', "All clear — no overdue debts, no stock emergencies. Focus on selling today! 🚀")
    else:
        mood = ('info', "Here's where to put your energy today.")

    greet_hour = datetime.now().hour
    greeting = 'Good morning' if greet_hour < 12 else ('Good afternoon' if greet_hour < 17 else 'Good evening')

    return {
        'greeting': greeting, 'first_name': (user.full_name or '').split(' ')[0],
        'today_label': f"{WEEKDAYS[today.weekday()]} {today.day} {today.strftime('%B %Y')}",
        'day_label': _label(day, today), 'day': D,
        'scope': 'All branches' if not branch_id else None,
        'show_money': show_money, 'show_profit': show_profit and show_money,
        'sales': sales, 'avg_rev': avg_rev, 'change': change, 'units_sold': units_sold,
        'top_items': items[:3], 'profit': profit, 'profit_complete': profit_complete,
        'profit_known': profit_known,
        'paid': paid, 'paid_total': sum(r['amt'] or 0 for r in paid),
        'new_debt': new_debt, 'quotes': quotes, 'expenses': expenses, 'returns': returns,
        'branches': branches, 'todo': todo[:7], 'mood': mood,
        'show_expenses': user.can('view_expenses'),
    }
