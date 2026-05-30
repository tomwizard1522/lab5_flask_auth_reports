import re
from flask import flash
from datetime import datetime, timezone, timedelta

MOSCOW_TZ = timezone(timedelta(hours=3))


def get_moscow_time():
    return datetime.now(MOSCOW_TZ)


class UserValidator:
    PASSWORD_SPECIAL_CHARS = "~!?@#$%^&*_-+()[]{}></\\|\"'.,:;"

    @staticmethod
    def validate_username(username):
        errors = []

        if not username or username.strip() == '':
            errors.append("Логин не может быть пустым")
            return errors

        username = username.strip()

        if len(username) < 5:
            errors.append("Логин должен содержать не менее 5 символов")

        if not re.match(r'^[a-zA-Z0-9]+$', username):
            errors.append("Логин может содержать только латинские буквы и цифры")

        return errors

    @staticmethod
    def validate_password(password, confirm_password=None):
        errors = []

        if not password or password.strip() == '':
            errors.append("Пароль не может быть пустым")
            return errors

        password = password.strip()

        if len(password) < 8:
            errors.append("Пароль должен содержать не менее 8 символов")

        if len(password) > 128:
            errors.append("Пароль не должен превышать 128 символов")

        if ' ' in password:
            errors.append("Пароль не должен содержать пробелов")

        has_upper = any(c.isupper() for c in password)
        has_lower = any(c.islower() for c in password)

        if not has_upper:
            errors.append("Пароль должен содержать хотя бы одну заглавную букву")

        if not has_lower:
            errors.append("Пароль должен содержать хотя бы одну строчную букву")

        has_digit = any(c.isdigit() for c in password)
        if not has_digit:
            errors.append("Пароль должен содержать хотя бы одну цифру")

        allowed_pattern = r'^[a-zA-Zа-яА-ЯёЁ0-9' + re.escape(UserValidator.PASSWORD_SPECIAL_CHARS) + r']+$'
        if not re.match(allowed_pattern, password):
            errors.append("Пароль содержит недопустимые символы")

        if confirm_password is not None and password != confirm_password:
            errors.append("Пароли не совпадают")

        return errors

    @staticmethod
    def validate_required_fields(data, fields, field_names):
        errors = {}
        for field in fields:
            value = data.get(field, '')
            if not value or value.strip() == '':
                field_name = field_names.get(field, field)
                errors[field] = f"Поле '{field_name}' не может быть пустым"
                flash(f'Ошибка: Поле "{field_name}" не может быть пустым', 'danger')
        return errors