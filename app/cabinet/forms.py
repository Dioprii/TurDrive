from flask_wtf import FlaskForm
from wtforms import StringField, SubmitField
from wtforms import IntegerField, BooleanField, FieldList, FormField
from wtforms.validators import DataRequired, Length, Regexp, Optional, NumberRange, Email


class ProfileForm(FlaskForm):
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
        Optional(),
        Regexp(r'^\+7 \(\d{3}\) \d{3}-\d{2}-\d{2}$',
               message='Формат: +7 (999) 999-99-99')
    ])
    birth_date = StringField('Дата рождения', validators=[
        Optional(),
        Regexp(r'^\d{2}\.\d{2}\.\d{4}$|^$', message='Формат: ДД.ММ.ГГГГ')
    ])
    submit = SubmitField('Сохранить')


class TravelerForm(FlaskForm):
    class Meta:
        csrf = False

    full_name = StringField('ФИО', validators=[
        DataRequired(message='Введите ФИО'),
        Length(min=5, max=150, message='От 5 до 150 символов'),
        Regexp(r'^[А-Яа-яЁёA-Za-z]+(\s[А-Яа-яЁёA-Za-z]+){1,3}$',
               message='Введите Фамилию Имя Отчество через пробел, только буквы')
    ])
    birth_date = StringField('Дата рождения', validators=[
        DataRequired(message='Укажите дату рождения'),
        Regexp(r'^\d{2}\.\d{2}\.\d{4}$', message='Формат: ДД.ММ.ГГГГ')
    ])
    phone = StringField('Номер телефона', validators=[
        DataRequired(message='Введите номер телефона'),
        Regexp(r'^\+7 \(\d{3}\) \d{3}-\d{2}-\d{2}$',
               message='Формат: +7 (999) 999-99-99')
    ])


class BookingForm(FlaskForm):
    num_persons = IntegerField('Количество туристов', validators=[
        DataRequired(),
        NumberRange(min=1, max=10, message='От 1 до 10 человек')
    ], default=1)
    with_insurance = BooleanField('Страховка')
    with_transfer  = BooleanField('Трансфер')
    travelers = FieldList(FormField(TravelerForm), min_entries=1)
    submit = SubmitField('Подтвердить бронирование')