from datetime import datetime, timezone
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


def now():
    return datetime.now(timezone.utc)


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(60), nullable=False)
    email = db.Column(db.String(254), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    created_at = db.Column(db.DateTime, default=now)
    practices = db.relationship('Practice', backref='user', cascade='all, delete-orphan')


class Practice(db.Model):
    """One group discussion or one voice chat."""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    kind = db.Column(db.String(10), nullable=False)  # 'group' or 'chat'
    topic = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=now)
    messages = db.relationship('Message', backref='practice', cascade='all, delete-orphan', order_by='Message.id')


class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    practice_id = db.Column(db.Integer, db.ForeignKey('practice.id'), nullable=False, index=True)
    speaker = db.Column(db.String(10), nullable=False)  # you, ben, tony, steeve, ai
    text = db.Column(db.Text, nullable=False)
    suggestion = db.Column(db.Text)  # sharper version of the user's sentence
    created_at = db.Column(db.DateTime, default=now)
