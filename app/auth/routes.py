import random
from datetime import datetime, timedelta, timezone
from datetime import datetime as dt


from flask import (Blueprint, render_template, redirect,
                url_for, flash, session, request)
from flask_login import login_user, logout_user, login_required, current_user
from passlib.hash import argon2

from app.extensions import db, limiter
from app.models import User, AuditLog
from app.auth.forms import (LoginForm, RegisterForm, OTPForm,
                            ResetRequestForm, ResetPasswordForm)

auth = Blueprint('auth', __name__)


# ---------- вспомогательные функции ----------

def log_action(action, user_id=None, details=None):
    entry = AuditLog(
        user_id=user_id,
        action=action,
        details=details,
        ip_address=request.remote_addr
    )
    db.session.add(entry)
    db.session.commit()


def generate_otp():
    return str(random.randint(100000, 999999))


def send_otp_email(user):
    code = generate_otp()
    user.otp_code = code
    user.otp_expires_at = datetime.now(timezone.utc) + timedelta(minutes=10)
    db.session.commit()
    print(f'\n{"="*40}')
    print(f'OTP КОД ДЛЯ {user.email}: {code}')
    print(f'{"="*40}\n')


def send_otp_phone(phone, code):
    # Заглушка — в продакшне подключить SMS-сервис (например, SMS.ru или Twilio)
    print(f'\n{"="*40}')
    print(f'SMS КОД ДЛЯ {phone}: {code}')
    print(f'{"="*40}\n')


# ---------- регистрация ----------

@auth.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect('/')

    form = RegisterForm()
    if form.validate_on_submit():
        # Проверка уникальности email
        if User.query.filter_by(email=form.email.data.lower()).first():
            flash('Этот email уже зарегистрирован', 'danger')
            return render_template('auth/register.html', form=form)

        # Проверка уникальности телефона
        if User.query.filter_by(phone=form.phone.data).first():
            flash('Этот номер телефона уже используется', 'danger')
            return render_template('auth/register.html', form=form)

        # Генерируем OTP для верификации телефона
        code = generate_otp()
        expires = (datetime.now(timezone.utc)
                + timedelta(minutes=10)).isoformat()

        # Сохраняем данные регистрации в сессии
        session['reg_data'] = {
            'email':     form.email.data.lower(),
            'phone':     form.phone.data,
            'full_name': form.full_name.data,
            'birth_date': form.birth_date.data,
            'password_hash': argon2.hash(form.password.data),
            'otp_code':  code,
            'otp_expires': expires
        }

        send_otp_phone(form.phone.data, code)
        flash('Код подтверждения отправлен на ваш номер телефона', 'info')
        return redirect(url_for('auth.verify_phone'))

    return render_template('auth/register.html', form=form)


@auth.route('/register/verify-phone', methods=['GET', 'POST'])
def verify_phone():
    reg_data = session.get('reg_data')
    if not reg_data:
        return redirect(url_for('auth.register'))

    form = OTPForm()
    if form.validate_on_submit():
        now = datetime.now(timezone.utc)
        expires = datetime.fromisoformat(reg_data['otp_expires'])

        if now > expires:
            flash('Код истёк. Зарегистрируйтесь заново', 'danger')
            session.pop('reg_data', None)
            return redirect(url_for('auth.register'))

        if form.code.data != reg_data['otp_code']:
            flash('Неверный код. Попробуйте ещё раз', 'danger')
            return render_template('auth/verify_phone.html', form=form,
                                phone=reg_data['phone'])

        # Создаём пользователя
        try:
            user = User(
                email=reg_data['email'],
                phone=reg_data['phone'],
                full_name=reg_data['full_name'],
                birth_date= dt.strptime(reg_data['birth_date'], '%d.%m.%Y').date()
                if reg_data.get('birth_date') else None,
                password_hash=reg_data['password_hash'],
                role='user',
                is_active=True
            )
            db.session.add(user)
            db.session.commit()
            session.pop('reg_data', None)
            log_action('REGISTER', user_id=user.id,
                    details=f'Новый пользователь: {user.email}')
            flash('Регистрация завершена! Войдите в аккаунт', 'success')
            return redirect(url_for('auth.login'))
        except Exception:
            db.session.rollback()
            flash('Ошибка при создании аккаунта. Попробуйте снова', 'danger')
            return redirect(url_for('auth.register'))

    return render_template('auth/verify_phone.html', form=form,
                        phone=reg_data.get('phone', ''))


# ---------- вход ----------

@auth.route('/login', methods=['GET', 'POST'])
@limiter.limit('10 per minute')
def login():
    if current_user.is_authenticated:
        return redirect('/')

    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(
            email=form.email.data.lower()
        ).first()

        if not user:
            flash('Неверный email или пароль', 'danger')
            return render_template('auth/login.html', form=form)

        if user.is_locked():
            flash('Аккаунт временно заблокирован. Попробуйте позже', 'danger')
            log_action('LOGIN_BLOCKED', user_id=user.id)
            return render_template('auth/login.html', form=form)

        if not user.is_active:
            flash('Аккаунт деактивирован', 'danger')
            return render_template('auth/login.html', form=form)

        if not argon2.verify(form.password.data, user.password_hash):
            user.failed_login_count += 1
            if user.failed_login_count >= 5:
                user.locked_until = (datetime.now(timezone.utc)
                                    + timedelta(minutes=15))
                flash('Слишком много попыток. Аккаунт заблокирован на 15 минут',
                    'danger')
                log_action('LOGIN_BLOCKED', user_id=user.id,
                        details='5 неверных попыток')
            else:
                flash('Неверный email или пароль', 'danger')
                log_action('LOGIN_FAIL', user_id=user.id)
            db.session.commit()
            return render_template('auth/login.html', form=form)

        user.failed_login_count = 0
        user.locked_until = None
        db.session.commit()

        send_otp_email(user)
        session['pending_user_id'] = user.id
        log_action('OTP_SENT', user_id=user.id)

        flash('Код подтверждения отправлен на ваш email', 'info')
        return redirect(url_for('auth.verify_otp'))

    return render_template('auth/login.html', form=form)


# ---------- 2FA при входе ----------

@auth.route('/verify-otp', methods=['GET', 'POST'])
def verify_otp():
    user_id = session.get('pending_user_id')
    if not user_id:
        return redirect(url_for('auth.login'))

    user = db.session.get(User, user_id)
    if not user:
        return redirect(url_for('auth.login'))

    form = OTPForm()
    if form.validate_on_submit():
        now = datetime.now(timezone.utc)

        if not user.otp_expires_at or user.otp_expires_at < now:
            flash('Код истёк. Войдите заново', 'danger')
            session.pop('pending_user_id', None)
            log_action('OTP_EXPIRED', user_id=user.id)
            return redirect(url_for('auth.login'))

        if form.code.data != user.otp_code:
            flash('Неверный код. Попробуйте ещё раз', 'danger')
            log_action('OTP_FAIL', user_id=user.id)
            return render_template('auth/verify_otp.html', form=form)

        user.otp_code = None
        user.otp_expires_at = None
        db.session.commit()

        session.pop('pending_user_id', None)
        login_user(user)
        log_action('LOGIN_OK', user_id=user.id)

        flash('Добро пожаловать!', 'success')
        if user.role == 'manager':
            return redirect('/manager/')
        return redirect('/cabinet/')

    return render_template('auth/verify_otp.html', form=form)


# ---------- выход ----------

@auth.route('/logout')
@login_required
def logout():
    log_action('LOGOUT', user_id=current_user.id)
    logout_user()
    flash('Вы вышли из аккаунта', 'info')
    return redirect('/')


# ---------- сброс пароля ----------

@auth.route('/reset-password', methods=['GET', 'POST'])
def reset_request():
    form = ResetRequestForm()
    if form.validate_on_submit():
        user = User.query.filter_by(
            email=form.email.data.lower()
        ).first()
        if user:
            send_otp_email(user)
            session['reset_user_id'] = user.id
            log_action('PASSWORD_RESET_REQUEST', user_id=user.id)
        flash('Если email зарегистрирован — код отправлен', 'info')
        return redirect(url_for('auth.reset_password'))
    return render_template('auth/reset_password.html',
                        form=form, step='request')


@auth.route('/reset-password/confirm', methods=['GET', 'POST'])
def reset_password():
    user_id = session.get('reset_user_id')
    if not user_id:
        return redirect(url_for('auth.reset_request'))

    user = db.session.get(User, user_id)
    if not user:
        return redirect(url_for('auth.reset_request'))

    otp_form = OTPForm()
    pwd_form = ResetPasswordForm()

    if 'otp_confirmed' not in session:
        if otp_form.validate_on_submit():
            now = datetime.now(timezone.utc)
            if (not user.otp_expires_at or user.otp_expires_at < now
                    or otp_form.code.data != user.otp_code):
                flash('Неверный или истёкший код', 'danger')
                return render_template('auth/reset_password.html',
                                    form=otp_form, step='otp')
            user.otp_code = None
            user.otp_expires_at = None
            db.session.commit()
            session['otp_confirmed'] = True
        return render_template('auth/reset_password.html',
                            form=otp_form, step='otp')

    if pwd_form.validate_on_submit():
        user.password_hash = argon2.hash(pwd_form.password.data)
        db.session.commit()
        session.pop('reset_user_id', None)
        session.pop('otp_confirmed', None)
        log_action('PASSWORD_RESET_OK', user_id=user.id)
        flash('Пароль успешно изменён', 'success')
        return redirect(url_for('auth.login'))

    return render_template('auth/reset_password.html',
                        form=pwd_form, step='new_password')