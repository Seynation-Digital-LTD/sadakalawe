"""Daily briefing — yesterday's numbers and today's to-do list (services/briefing.py)."""
from datetime import date

from flask import Blueprint, render_template, jsonify
from flask_login import login_required, current_user

from database import execute_db
from services import briefing as svc

bp = Blueprint('briefing', __name__, url_prefix='/briefing')


@bp.route('/')
@login_required
def page():
    return render_template('briefing/page.html', b=svc.build(current_user))


@bp.route('/popup')
@login_required
def popup():
    """Just the briefing body, loaded into the once-a-day popup."""
    return render_template('briefing/_content.html', b=svc.build(current_user))


@bp.route('/seen', methods=['POST'])
@login_required
def seen():
    execute_db("UPDATE users SET briefing_seen=? WHERE id=?", (date.today().isoformat(), current_user.id))
    return jsonify(ok=True)
