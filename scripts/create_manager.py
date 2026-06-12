import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app
from app.extensions import db
from app.models import User
from passlib.hash import argon2

app = create_app()

with app.app_context():
    email    = input('Email менеджера: ').strip()
    name     = input('Полное имя: ').strip()
    password = input('Пароль: ').strip()

    if User.query.filter_by(email=email).first():
        print('Пользователь с таким email уже существует!')
    else:
        manager = User(
            email         = email.lower(),
            password_hash = argon2.hash(password),
            full_name     = name,
            role          = 'manager',
            is_active     = True
        )
        db.session.add(manager)
        db.session.commit()
        print(f'Менеджер {email} создан успешно!')