import uuid
from datetime import datetime, timezone
from datetime import datetime as dt

from flask import (Blueprint, render_template, redirect,
                flash, request, abort)
from flask_login import login_required, current_user

from app.extensions import db
from app.models import (Tour, Booking, BookingTraveler,
                        Favorite, AuditLog)
from app.cabinet.forms import ProfileForm, BookingForm

cabinet = Blueprint('cabinet', __name__, url_prefix='/cabinet')


def log_action(action, user_id=None, entity_type=None,
            entity_id=None, details=None):
    entry = AuditLog(
        user_id=user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=details,
        ip_address=request.remote_addr
    )
    db.session.add(entry)
    db.session.commit()


def parse_date(s):
    if not s:
        return None
    try:
        return dt.strptime(s.strip(), '%d.%m.%Y').date()
    except Exception:
        return None


# ---------- профиль ----------

@cabinet.route('/')
@login_required
def profile():
    return render_template('cabinet/profile.html')


@cabinet.route('/edit', methods=['GET', 'POST'])
@login_required
def edit_profile():
    if request.method == 'POST':
        form = ProfileForm()
    else:
        form = ProfileForm(
            full_name=current_user.full_name,
            email=current_user.email,
            phone=current_user.phone,
            birth_date=current_user.birth_date.strftime('%d.%m.%Y')
                    if current_user.birth_date else ''
        )

    if form.validate_on_submit():
        from datetime import datetime as dt
        new_email = form.email.data.lower().strip()

        if new_email != current_user.email:
            from app.models import User
            if User.query.filter_by(email=new_email).first():
                flash('Этот email уже используется', 'danger')
                return render_template('cabinet/edit_profile.html', form=form)

        current_user.full_name = form.full_name.data.strip()
        current_user.email     = new_email
        current_user.phone     = form.phone.data or None
        if form.birth_date.data:
            try:
                current_user.birth_date = dt.strptime(
                    form.birth_date.data, '%d.%m.%Y'
                ).date()
            except Exception:
                pass
        db.session.commit()
        log_action('PROFILE_EDIT', user_id=current_user.id)
        flash('Профиль обновлён', 'success')
        return redirect('/cabinet/')

    return render_template('cabinet/edit_profile.html', form=form)


# ---------- избранное ----------

@cabinet.route('/favorites')
@login_required
def favorites():
    favs = Favorite.query.filter_by(user_id=current_user.id).all()
    return render_template('cabinet/favorites.html', favorites=favs)


@cabinet.route('/favorites/toggle/<int:tour_id>', methods=['POST'])
@login_required
def toggle_favorite(tour_id):
    tour = db.session.get(Tour, tour_id)
    if not tour:
        abort(404)
    fav = Favorite.query.filter_by(
        user_id=current_user.id, tour_id=tour_id
    ).first()
    if fav:
        db.session.delete(fav)
        db.session.commit()
        return {'status': 'removed'}, 200
    else:
        fav = Favorite(user_id=current_user.id, tour_id=tour_id)
        db.session.add(fav)
        db.session.commit()
        return {'status': 'added'}, 200


# ---------- бронирования ----------

@cabinet.route('/bookings')
@login_required
def bookings():
    my_bookings = Booking.query.filter_by(
        user_id=current_user.id
    ).order_by(Booking.booked_at.desc()).all()
    return render_template('cabinet/bookings.html', bookings=my_bookings)


@cabinet.route('/bookings/<int:booking_id>')
@login_required
def booking_detail(booking_id):
    booking = db.session.get(Booking, booking_id)
    if not booking or booking.user_id != current_user.id:
        abort(403)
    return render_template('cabinet/booking_detail.html', booking=booking)


@cabinet.route('/bookings/create/<int:tour_id>', methods=['GET', 'POST'])
@login_required
def booking_create(tour_id):
    tour = db.session.get(Tour, tour_id)
    if not tour or not tour.is_active:
        abort(404)
    if tour.available_seats <= 0:
        flash('К сожалению, мест на этот тур не осталось', 'danger')
        return redirect(f'/tours/{tour_id}')

    form = BookingForm()

    if request.method == 'POST':
        num = request.form.get('num_persons', 1, type=int)
        while len(form.travelers) < num:
            form.travelers.append_entry()

    if form.validate_on_submit():
        # ПРОВЕРКА СОВЕРШЕННОЛЕТИЯ
        from datetime import date
        num = form.num_persons.data

        # Проверка: хотя бы один совершеннолетний турист
        has_adult = False
        today = date.today()
        for i, t_form in enumerate(form.travelers):
            if i >= num:
                break
            bd = parse_date(t_form.birth_date.data)
            if bd:
                age = (today - bd).days // 365
                if age >= 18:
                    has_adult = True
                    break

        if not has_adult:
            flash('Бронирование невозможно: среди туристов должен быть '
                'хотя бы один совершеннолетний (18+)', 'danger')
            return render_template('cabinet/booking_create.html',
                                form=form, tour=tour)

        num = form.num_persons.data
        if num > tour.available_seats:
            flash(f'Доступно только {tour.available_seats} мест', 'danger')
            return render_template('cabinet/booking_create.html',
                                form=form, tour=tour)

        price = float(tour.discounted_price) * num
        if form.with_insurance.data:
            price += 1500 * num
        if form.with_transfer.data:
            price += 800 * num

        order_number = f'TD-{datetime.now().year}-{uuid.uuid4().hex[:6].upper()}'

        try:
            booking = Booking(
                user_id=current_user.id,
                tour_id=tour.id,
                order_number=order_number,
                num_persons=num,
                total_price=price,
                with_insurance=form.with_insurance.data,
                with_transfer=form.with_transfer.data,
                status='pending'
            )
            db.session.add(booking)
            db.session.flush()

            for i, t_form in enumerate(form.travelers):
                if i >= num:
                    break
                traveler = BookingTraveler(
                    booking_id=booking.id,
                    full_name=t_form.full_name.data,
                    birth_date=parse_date(t_form.birth_date.data),
                    passport_series=None,
                    passport_number=t_form.phone.data or None,
                    passport_issued=None,
                    is_lead=(i == 0)
                )
                db.session.add(traveler)

            tour.booked_seats += num
            db.session.commit()

            log_action('BOOKING_CREATE', user_id=current_user.id,
                    entity_type='booking', entity_id=booking.id,
                    details=f'Тур: {tour.title}, заказ: {order_number}')

            flash(f'Бронирование создано! Номер заказа: {order_number}',
                'success')
            return redirect(f'/cabinet/bookings/{booking.id}')

        except Exception as e:
            db.session.rollback()
            flash('Произошла ошибка при создании брони. Попробуйте снова',
                'danger')
    
    if len(form.travelers) == 0:
        form.travelers.append_entry()

    return render_template('cabinet/booking_create.html',
                        form=form, tour=tour)


@cabinet.route('/bookings/<int:booking_id>/cancel', methods=['POST'])
@login_required
def booking_cancel(booking_id):
    booking = db.session.get(Booking, booking_id)
    if not booking or booking.user_id != current_user.id:
        abort(403)
    if booking.status != 'pending':
        flash('Отменить можно только неподтверждённую бронь', 'warning')
        return redirect(f'/cabinet/bookings/{booking_id}')
    try:
        booking.status = 'cancelled'
        booking.tour.booked_seats -= booking.num_persons
        db.session.commit()
        log_action('BOOKING_CANCEL', user_id=current_user.id,
                entity_type='booking', entity_id=booking.id)
        flash('Бронирование отменено', 'info')
    except Exception:
        db.session.rollback()
        flash('Ошибка при отмене брони', 'danger')
    return redirect('/cabinet/bookings')