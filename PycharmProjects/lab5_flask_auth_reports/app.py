from flask import Flask, render_template, redirect, url_for, request, flash, session
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
import secrets

from database import db, User, Role, VisitLog, get_moscow_time
from models import UserLogin
from forms import UserValidator
from blueprints.reports import reports_bp

app = Flask(__name__)
app.config['SECRET_KEY'] = secrets.token_hex(16)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///users.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

app.register_blueprint(reports_bp)

db.init_app(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Для доступа к этой странице необходимо авторизоваться.'
login_manager.login_message_category = 'warning'


@login_manager.user_loader
def load_user(user_id):
    return UserLogin.get(int(user_id))


@app.context_processor
def inject_user():
    return dict(current_user=current_user, now=get_moscow_time())


@app.before_request
def log_visit():
    if not request.endpoint:
        return

    excluded_endpoints = ['static', 'logout']
    if request.endpoint in excluded_endpoints:
        return

    visit_log = VisitLog(
        path=request.path,
        user_id=current_user.id if current_user.is_authenticated else None
    )
    db.session.add(visit_log)
    db.session.commit()


with app.app_context():
    db.create_all()

    if not Role.query.first():
        roles = [
            Role(name='Администратор', description='Полный доступ к системе'),
            Role(name='Пользователь', description='Обычный пользователь')
        ]
        for role in roles:
            db.session.add(role)
        db.session.commit()


@app.route('/')
def index():
    users = User.query.all()
    return render_template('index.html', users=users)


@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        remember = request.form.get('remember') == 'on'

        has_error = False
        if not username:
            flash('Ошибка: Поле "Логин" не может быть пустым', 'danger')
            has_error = True
        if not password:
            flash('Ошибка: Поле "Пароль" не может быть пустым', 'danger')
            has_error = True

        if has_error:
            return render_template('login.html')

        user = User.query.filter_by(username=username).first()

        if user and check_password_hash(user.password_hash, password):
            login_user(UserLogin(user), remember=remember)
            flash('Вы успешно вошли в систему!', 'success')

            next_page = request.args.get('next')
            return redirect(next_page) if next_page else redirect(url_for('index'))
        else:
            flash('Неверный логин или пароль!', 'danger')

    return render_template('login.html')


@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Вы вышли из системы.', 'info')
    return redirect(url_for('index'))


@app.route('/user/<int:user_id>')
def user_view(user_id):
    user = User.query.get_or_404(user_id)
    return render_template('user_view.html', user=user)


@app.route('/user/create', methods=['GET', 'POST'])
@login_required
def user_create():
    if not current_user.has_role('Администратор'):
        flash('У вас недостаточно прав для создания пользователей!', 'danger')
        return redirect(url_for('index'))

    roles = Role.query.all()
    errors = {}
    form_data = {}

    if request.method == 'POST':
        form_data = {
            'username': request.form.get('username', ''),
            'password': request.form.get('password', ''),
            'confirm_password': request.form.get('confirm_password', ''),
            'last_name': request.form.get('last_name', ''),
            'first_name': request.form.get('first_name', ''),
            'patronymic': request.form.get('patronymic', ''),
            'role_id': request.form.get('role_id')
        }

        form_data['username'] = form_data['username'].strip()
        form_data['first_name'] = form_data['first_name'].strip()

        field_names = {
            'username': 'Логин',
            'password': 'Пароль',
            'confirm_password': 'Подтверждение пароля',
            'first_name': 'Имя'
        }

        required_errors = UserValidator.validate_required_fields(
            form_data,
            ['username', 'password', 'confirm_password', 'first_name'],
            field_names
        )
        errors.update(required_errors)

        if 'username' not in errors and form_data['username']:
            username_errors = UserValidator.validate_username(form_data['username'])
            if username_errors:
                errors['username'] = username_errors
                for error in username_errors:
                    flash(f'Ошибка в поле "Логин": {error}', 'danger')

        if 'username' not in errors and form_data['username']:
            if User.query.filter_by(username=form_data['username']).first():
                errors['username'] = ['Пользователь с таким логином уже существует']
                flash('Ошибка: Пользователь с таким логином уже существует', 'danger')

        if 'password' not in errors and form_data['password']:
            password_errors = UserValidator.validate_password(
                form_data['password'], form_data['confirm_password']
            )
            if password_errors:
                errors['password'] = password_errors
                for error in password_errors:
                    flash(f'Ошибка в поле "Пароль": {error}', 'danger')

        if not errors:
            try:
                user = User(
                    username=form_data['username'],
                    password_hash=generate_password_hash(form_data['password']),
                    last_name=form_data['last_name'].strip() if form_data['last_name'] else None,
                    first_name=form_data['first_name'],
                    patronymic=form_data['patronymic'].strip() if form_data['patronymic'] else None,
                    role_id=form_data['role_id'] if form_data['role_id'] else None
                )
                db.session.add(user)
                db.session.commit()

                flash(f'Пользователь {user.full_name} успешно создан!', 'success')
                return redirect(url_for('index'))
            except Exception as e:
                flash(f'Ошибка при создании пользователя: {str(e)}', 'danger')
        else:
            if not any(msg for msg in flash('danger')):
                flash('Пожалуйста, исправьте ошибки в форме.', 'danger')

    return render_template('user_form.html',
                           roles=roles,
                           errors=errors,
                           form_data=form_data,
                           action='create')


@app.route('/user/<int:user_id>/edit', methods=['GET', 'POST'])
@login_required
def user_edit(user_id):
    user = User.query.get_or_404(user_id)
    roles = Role.query.all()
    errors = {}
    form_data = {}
    if not current_user.has_role('Администратор') and current_user.id != user_id:
        flash('У вас недостаточно прав для редактирования этого профиля!', 'danger')
        return redirect(url_for('index'))

    is_admin = current_user.has_role('Администратор')

    if request.method == 'POST':
        form_data = {
            'last_name': request.form.get('last_name', ''),
            'first_name': request.form.get('first_name', ''),
            'patronymic': request.form.get('patronymic', ''),
            'role_id': request.form.get('role_id')
        }

        form_data['first_name'] = form_data['first_name'].strip()
        if not form_data['first_name']:
            errors['first_name'] = 'Поле "Имя" не может быть пустым'
            flash('Ошибка: Поле "Имя" не может быть пустым', 'danger')

        if not errors:
            try:
                user.last_name = form_data['last_name'].strip() if form_data['last_name'] else None
                user.first_name = form_data['first_name']
                user.patronymic = form_data['patronymic'].strip() if form_data['patronymic'] else None

                if is_admin:
                    user.role_id = form_data['role_id'] if form_data['role_id'] else None

                db.session.commit()

                flash(f'Профиль пользователя {user.full_name} успешно обновлён!', 'success')
                return redirect(url_for('index'))
            except Exception as e:
                flash(f'Ошибка при обновлении профиля: {str(e)}', 'danger')
    else:
        form_data = {
            'last_name': user.last_name or '',
            'first_name': user.first_name or '',
            'patronymic': user.patronymic or '',
            'role_id': str(user.role_id) if user.role_id else ''
        }
    if is_admin:
        template = 'user_form.html'
    else:
        template = 'user_edit_self.html'

    return render_template(template,
                           user=user,
                           roles=roles,
                           errors=errors,
                           form_data=form_data,
                           action='edit')

@app.route('/user/<int:user_id>/delete', methods=['POST'])
@login_required
def user_delete(user_id):
    if not current_user.has_role('Администратор') and current_user.id != user_id:
        flash('У вас недостаточно прав для удаления этого профиля!', 'danger')
        return redirect(url_for('index'))

    user = User.query.get_or_404(user_id)

    try:
        full_name = user.full_name
        db.session.delete(user)
        db.session.commit()
        flash(f'Пользователь {full_name} успешно удалён!', 'success')

        if current_user.id == user_id:
            logout_user()
        return redirect(url_for('index'))
    except Exception as e:
        flash(f'Ошибка при удалении пользователя: {str(e)}', 'danger')

    return redirect(url_for('index'))


@app.route('/change-password', methods=['GET', 'POST'])
@login_required
def change_password():
    errors = {}

    if request.method == 'POST':
        old_password = request.form.get('old_password', '')
        new_password = request.form.get('new_password', '')
        confirm_password = request.form.get('confirm_password', '')

        has_error = False

        if not old_password:
            errors['old_password'] = 'Поле "Текущий пароль" не может быть пустым'
            flash('Ошибка: Поле "Текущий пароль" не может быть пустым', 'danger')
            has_error = True

        if not new_password:
            errors['new_password'] = 'Поле "Новый пароль" не может быть пустым'
            flash('Ошибка: Поле "Новый пароль" не может быть пустым', 'danger')
            has_error = True

        if not has_error:
            user = User.query.get(current_user.id)
            if not check_password_hash(user.password_hash, old_password):
                errors['old_password'] = 'Неверный текущий пароль'
                flash('Ошибка: Неверный текущий пароль', 'danger')

            password_errors = UserValidator.validate_password(new_password, confirm_password)
            if password_errors:
                errors['new_password'] = password_errors
                for error in password_errors:
                    flash(f'Ошибка в поле "Новый пароль": {error}', 'danger')

        if not errors:
            try:
                user = User.query.get(current_user.id)
                user.password_hash = generate_password_hash(new_password)
                db.session.commit()
                flash('Пароль успешно изменён!', 'success')
                return redirect(url_for('index'))
            except Exception as e:
                flash(f'Ошибка при смене пароля: {str(e)}', 'danger')

    return render_template('change_password.html', errors=errors)


if __name__ == '__main__':
    app.run(debug=True)