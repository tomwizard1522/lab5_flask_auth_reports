from flask_login import UserMixin
from database import db


class UserLogin(UserMixin):

    def __init__(self, user):
        self.id = user.id
        self.user = user

    @staticmethod
    def get(user_id):
        user = db.session.get(User, user_id)
        if not user:
            return None
        return UserLogin(user)

    @property
    def username(self):
        return self.user.username

    @property
    def full_name(self):
        return self.user.full_name

    def has_role(self, role_name):
        return self.user.has_role(role_name)

from database import User, Role, VisitLog