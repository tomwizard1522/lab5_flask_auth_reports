from flask import Blueprint, render_template, request, Response, current_app
from flask_login import login_required, current_user
from sqlalchemy import func
import csv
import io
from datetime import datetime

from database import db, VisitLog, User

reports_bp = Blueprint('reports', __name__, url_prefix='/reports')


def check_rights(required_role=None):
    def decorator(f):
        from functools import wraps
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated:
                from flask import flash, redirect, url_for
                flash('Для доступа к этой странице необходимо авторизоваться.', 'warning')
                return redirect(url_for('login'))

            if required_role == 'admin' and not current_user.has_role('Администратор'):
                from flask import flash, redirect, url_for
                flash('У вас недостаточно прав для доступа к данной странице.', 'danger')
                return redirect(url_for('index'))

            return f(*args, **kwargs)

        return decorated_function

    return decorator


@reports_bp.route('/visit-logs')
@login_required
def visit_logs():
    page = request.args.get('page', 1, type=int)
    per_page = 20

    if current_user.has_role('Администратор'):
        query = VisitLog.query
    else:
        query = VisitLog.query.filter_by(user_id=current_user.id)

    pagination = query.order_by(VisitLog.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )

    return render_template('reports/visit_logs.html', pagination=pagination)


@reports_bp.route('/page-stats')
@login_required
@check_rights('admin')
def page_stats():
    stats = db.session.query(
        VisitLog.path,
        func.count(VisitLog.id).label('count')
    ).group_by(VisitLog.path).order_by(func.count(VisitLog.id).desc()).all()

    return render_template('reports/page_stats.html', stats=stats, enumerate=enumerate)


@reports_bp.route('/user-stats')
@login_required
@check_rights('admin')
def user_stats():
    stats = db.session.query(
        User,
        func.count(VisitLog.id).label('count')
    ).outerjoin(VisitLog).group_by(User.id).order_by(
        func.count(VisitLog.id).desc()
    ).all()

    anon_count = db.session.query(VisitLog).filter_by(user_id=None).count()

    return render_template('reports/user_stats.html', stats=stats, anon_count=anon_count, enumerate=enumerate)


@reports_bp.route('/export-page-stats.csv')
@login_required
@check_rights('admin')
def export_page_stats_csv():
    stats = db.session.query(
        VisitLog.path,
        func.count(VisitLog.id).label('count')
    ).group_by(VisitLog.path).order_by(func.count(VisitLog.id).desc()).all()

    output = io.StringIO()

    output_bytes = io.BytesIO()
    output_bytes.write('\ufeff'.encode('utf-8'))

    text_io = io.TextIOWrapper(output_bytes, encoding='utf-8', write_through=True)
    writer = csv.writer(text_io, delimiter=';')

    writer.writerow(['№', 'Страница', 'Количество посещений'])

    for i, (path, count) in enumerate(stats, 1):
        writer.writerow([i, path, count])

    text_io.flush()
    output_bytes.seek(0)

    return Response(
        output_bytes.getvalue(),
        mimetype='text/csv',
        headers={'Content-Disposition': 'attachment; filename=page_stats.csv'}
    )


@reports_bp.route('/export-user-stats.csv')
@login_required
@check_rights('admin')
def export_user_stats_csv():
    stats = db.session.query(
        User,
        func.count(VisitLog.id).label('count')
    ).outerjoin(VisitLog).group_by(User.id).order_by(
        func.count(VisitLog.id).desc()
    ).all()

    output_bytes = io.BytesIO()
    output_bytes.write('\ufeff'.encode('utf-8'))

    text_io = io.TextIOWrapper(output_bytes, encoding='utf-8', write_through=True)
    writer = csv.writer(text_io, delimiter=';')

    writer.writerow(['№', 'Пользователь', 'Количество посещений'])

    i = 1
    for user, count in stats:
        if user:
            user_name = user.full_name
        else:
            continue
        writer.writerow([i, user_name, count])
        i += 1

    anon_count = db.session.query(VisitLog).filter_by(user_id=None).count()
    if anon_count > 0:
        writer.writerow([i, "Неаутентифицированный пользователь", anon_count])

    text_io.flush()
    output_bytes.seek(0)

    return Response(
        output_bytes.getvalue(),
        mimetype='text/csv',
        headers={'Content-Disposition': 'attachment; filename=user_stats.csv'}
    )