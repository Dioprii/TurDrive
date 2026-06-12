from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField
from wtforms.validators import (DataRequired, Email, Length,
                                 EqualTo, Regexp, Optional, ValidationError)
import re


def validate_password_strength(form, field):
    password = field.data
    errors = []
    if len(password) < 8:
        errors.append('минимум 8 символов')
    if not re.search(r'[A-ZА-ЯЁ]', password):
        errors.append('хотя бы одна заглавная буква')
    if not re.search(r'[a-zа-яё]', password):
        errors.append('хотя бы одна строчная буква')
    if not re.search(r'\d', password):
        errors.append('хотя бы одна цифра')
    if not re.search(r'[!@#$%^&*()_+\-=\[\]{};\':"\\|,.<>\/?]', password):
        errors.append('хотя бы один спецсимвол (!@#$%^&* и др.)')
    if errors:
        raise ValidationError('Пароль должен содержать: ' + ', '.join(errors))


class RegisterForm(FlaskForm):
    full_name = StringField('Полное имя', validators=[
        DataRequired(message='Введите имя'),
        Length(min=5, max=100, message='От 5 до 100 символов'),
        Regexp(r'^[А-Яа-яЁёA-Za-z]+(\s[А-Яа-яЁёA-Za-z]+){1,3}$',
               message='Введите Фамилию Имя Отчество через пробел, только буквы')
    ])
    email = StringField('Email', validators=[
        DataRequired(message='Введите email'),
        Email(message='Некорректный email'),
        Length(max=254)
    ])
    phone = StringField('Телефон', validators=[
        DataRequired(message='Введите номер телефона'),
        Regexp(r'^\+7 \(\d{3}\) \d{3}-\d{2}-\d{2}$',
               message='Формат: +7 (999) 999-99-99')
    ])
    birth_date = StringField('Дата рождения', validators=[
        DataRequired(message='Укажите дату рождения'),
        Regexp(r'^\d{2}\.\d{2}\.\d{4}$', message='Формат: ДД.ММ.ГГГГ')
    ])
    password = PasswordField('Пароль', validators=[
        DataRequired(message='Введите пароль'),
        Length(min=8, max=64, message='От 8 до 64 символов'),
        validate_password_strength
    ])
    password2 = PasswordField('Повторите пароль', validators=[
        DataRequired(message='Повторите пароль'),
        EqualTo('password', message='Пароли не совпадают')
    ])
    submit = SubmitField('Зарегистрироваться')


class LoginForm(FlaskForm):
    email = StringField('Email', validators=[
        DataRequired(message='Введите email'),
        Email(message='Некорректный email')
    ])
    password = PasswordField('Пароль', validators=[
        DataRequired(message='Введите пароль')
    ])
    submit = SubmitField('Войти')


class OTPForm(FlaskForm):
    code = StringField('Код подтверждения', validators=[
        DataRequired(message='Введите код'),
        Length(min=6, max=6, message='Код состоит из 6 цифр'),
        Regexp(r'^\d{6}$', message='Только цифры')
    ])
    submit = SubmitField('Подтвердить')


class ResetRequestForm(FlaskForm):
    email = StringField('Email', validators=[
        DataRequired(message='Введите email'),
        Email(message='Некорректный email')
    ])
    submit = SubmitField('Отправить инструкции')


class ResetPasswordForm(FlaskForm):
    password = PasswordField('Новый пароль', validators=[
        DataRequired(message='Введите пароль'),
        Length(min=8, max=64, message='От 8 до 64 символов'),
        validate_password_strength
    ])
    password2 = PasswordField('Повторите пароль', validators=[
        DataRequired(message='Повторите пароль'),
        EqualTo('password', message='Пароли не совпадают')
    ])
    submit = SubmitField('Сохранить пароль')