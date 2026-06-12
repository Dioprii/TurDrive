import os
import uuid as uuid_lib
from flask import (Blueprint, render_template, redirect,
                url_for, flash, request, abort, current_app)
from flask_login import login_required, current_user
from functools import wraps
from werkzeug.utils import secure_filename

from app.extensions import db
from app.models import User, Tour, Booking, Destination, AuditLog

manager = Blueprint('manager', __name__, url_prefix='/manager')


# ---------- вспомогательные функции ----------

def manager_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'manager':
            abort(403)
        return f(*args, **kwargs)
    return decorated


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


def save_image(file):
    if not file or file.filename == '':
        return None
    ext = file.filename.rsplit('.', 1)[-1].lower()
    allowed = current_app.config.get('ALLOWED_EXTENSIONS',
                                    {'jpg', 'jpeg', 'png', 'webp'})
    if ext not in allowed:
        return None
    filename = f"{uuid_lib.uuid4().hex}.{ext}"
    upload_folder = current_app.config['UPLOAD_FOLDER']
    os.makedirs(upload_folder, exist_ok=True)
    file.save(os.path.join(upload_folder, filename))
    return filename


# ---------- дашборд ----------

@manager.route('/')
@login_required
@manager_required
def dashboard():
    total_tours    = Tour.query.filter_by(is_active=True).count()
    total_bookings = Booking.query.count()
    pending        = Booking.query.filter_by(status='pending').count()
    total_users    = User.query.filter_by(role='user').count()
    recent_bookings = Booking.query.order_by(
        Booking.booked_at.desc()
    ).limit(5).all()
    return render_template('manager/dashboard.html',
                        total_tours=total_tours,
                        total_bookings=total_bookings,
                        pending=pending,
                        total_users=total_users,
                        recent_bookings=recent_bookings)


# ---------- туры ----------

@manager.route('/tours')
@login_required
@manager_required
def tours():
    all_tours = Tour.query.order_by(Tour.created_at.desc()).all()
    return render_template('manager/tours.html', tours=all_tours)


@manager.route('/tours/create', methods=['GET', 'POST'])
@login_required
@manager_required
def tour_create():
    destinations = Destination.query.filter_by(is_active=True).all()
    if request.method == 'POST':
        try:
            tour = Tour(
                destination_id = int(request.form['destination_id']),
                title          = request.form['title'].strip(),
                description    = request.form.get('description', '').strip(),
                hotel_name     = request.form.get('hotel_name', '').strip(),
                hotel_stars    = int(request.form.get('hotel_stars', 3)),
                meal_type      = request.form.get('meal_type', 'BB'),
                departure_date = request.form['departure_date'],
                return_date    = request.form['return_date'],
                price_rub      = float(request.form['price_rub']),
                is_hot         = 'is_hot' in request.form,
                discount_pct   = int(request.form.get('discount_pct', 0)),
                total_seats    = int(request.form['total_seats']),
                has_insurance  = 'has_insurance' in request.form,
                has_transfer   = 'has_transfer' in request.form,
                image_filename = save_image(request.files.get('image')),
                is_active      = True,
                created_by     = current_user.id
            )
            db.session.add(tour)
            db.session.commit()
            log_action('TOUR_CREATE', user_id=current_user.id,
                    entity_type='tour', entity_id=tour.id,
                    details=f'Создан тур: {tour.title}')
            flash('Тур успешно создан', 'success')
            return redirect('/manager/tours')
        except Exception as e:
            db.session.rollback()
            flash(f'Ошибка при создании тура: {str(e)}', 'danger')
    return render_template('manager/tour_form.html',
                        destinations=destinations, tour=None)


@manager.route('/tours/<int:tour_id>/edit', methods=['GET', 'POST'])
@login_required
@manager_required
def tour_edit(tour_id):
    tour = db.session.get(Tour, tour_id)
    if not tour:
        abort(404)
    destinations = Destination.query.filter_by(is_active=True).all()
    if request.method == 'POST':
        try:
            tour.destination_id = int(request.form['destination_id'])
            tour.title          = request.form['title'].strip()
            tour.description    = request.form.get('description', '').strip()
            tour.hotel_name     = request.form.get('hotel_name', '').strip()
            tour.hotel_stars    = int(request.form.get('hotel_stars', 3))
            tour.meal_type      = request.form.get('meal_type', 'BB')
            tour.departure_date = request.form['departure_date']
            tour.return_date    = request.form['return_date']
            tour.price_rub      = float(request.form['price_rub'])
            tour.is_hot         = 'is_hot' in request.form
            tour.discount_pct   = int(request.form.get('discount_pct', 0))
            tour.total_seats    = int(request.form['total_seats'])
            tour.has_insurance  = 'has_insurance' in request.form
            tour.has_transfer   = 'has_transfer' in request.form
            tour.is_active      = 'is_active' in request.form
            new_image = save_image(request.files.get('image'))
            if new_image:
                tour.image_filename = new_image
            db.session.commit()
            log_action('TOUR_EDIT', user_id=current_user.id,
                    entity_type='tour', entity_id=tour.id,
                    details=f'Изменён тур: {tour.title}')
            flash('Тур обновлён', 'success')
            return redirect('/manager/tours')
        except Exception as e:
            db.session.rollback()
            flash(f'Ошибка: {str(e)}', 'danger')
    return render_template('manager/tour_form.html',
                        destinations=destinations, tour=tour)


@manager.route('/tours/<int:tour_id>/delete', methods=['POST'])
@login_required
@manager_required
def tour_delete(tour_id):
    tour = db.session.get(Tour, tour_id)
    if not tour:
        abort(404)
    try:
        tour.is_active = False
        db.session.commit()
        log_action('TOUR_DELETE', user_id=current_user.id,
                entity_type='tour', entity_id=tour.id,
                details=f'Деактивирован тур: {tour.title}')
        flash('Тур деактивирован', 'info')
    except Exception:
        db.session.rollback()
        flash('Ошибка при деактивации', 'danger')
    return redirect('/manager/tours')


# ---------- направления ----------

@manager.route('/destinations')
@login_required
@manager_required
def destinations():
    all_dest = Destination.query.order_by(Destination.country).all()
    return render_template('manager/destinations.html', destinations=all_dest)


@manager.route('/destinations/create', methods=['GET', 'POST'])
@login_required
@manager_required
def destination_create():
    if request.method == 'POST':
        try:
            dest = Destination(
                country     = request.form['country'].strip(),
                city        = request.form['city'].strip(),
                resort      = request.form.get('resort', '').strip() or None,
                description = request.form.get('description', '').strip() or None
            )
            db.session.add(dest)
            db.session.commit()
            flash('Направление добавлено', 'success')
            return redirect('/manager/destinations')
        except Exception as e:
            db.session.rollback()
            flash(f'Ошибка: {str(e)}', 'danger')
    return render_template('manager/destination_form.html', dest=None)


# ---------- брони ----------

@manager.route('/bookings')
@login_required
@manager_required
def bookings():
    status = request.args.get('status', '')
    query = Booking.query.order_by(Booking.booked_at.desc())
    if status:
        query = query.filter_by(status=status)
    all_bookings = query.all()
    return render_template('manager/bookings.html',
                        bookings=all_bookings, status=status)


@manager.route('/bookings/<int:booking_id>/status', methods=['POST'])
@login_required
@manager_required
def booking_status(booking_id):
    booking = db.session.get(Booking, booking_id)
    if not booking:
        abort(404)
    new_status = request.form.get('status')
    allowed = ['pending', 'confirmed', 'cancelled', 'completed']
    if new_status not in allowed:
        flash('Недопустимый статус', 'danger')
        return redirect('/manager/bookings')
    try:
        old_status = booking.status
        booking.status = new_status
        booking.updated_by = current_user.id
        db.session.commit()
        log_action('BOOKING_STATUS_CHANGE', user_id=current_user.id,
                entity_type='booking', entity_id=booking.id,
                details=f'{old_status} → {new_status}')
        flash('Статус обновлён', 'success')
    except Exception:
        db.session.rollback()
        flash('Ошибка при обновлении статуса', 'danger')
    return redirect('/manager/bookings')


# ---------- пользователи ----------

@manager.route('/users')
@login_required
@manager_required
def users():
    all_users = User.query.order_by(User.created_at.desc()).all()
    return render_template('manager/users.html', users=all_users)


@manager.route('/users/<int:user_id>/toggle', methods=['POST'])
@login_required
@manager_required
def user_toggle(user_id):
    user = db.session.get(User, user_id)
    if not user or user.role == 'manager':
        abort(403)
    try:
        user.is_active = not user.is_active
        db.session.commit()
        action = 'USER_ACTIVATE' if user.is_active else 'USER_DEACTIVATE'
        log_action(action, user_id=current_user.id,
                entity_type='user', entity_id=user.id)
        status = 'активирован' if user.is_active else 'деактивирован'
        flash(f'Пользователь {status}', 'info')
    except Exception:
        db.session.rollback()
        flash('Ошибка', 'danger')
    return redirect('/manager/users')


# ---------- логи ----------

@manager.route('/logs')
@login_required
@manager_required
def logs():
    page = request.args.get('page', 1, type=int)
    logs = AuditLog.query.order_by(
        AuditLog.created_at.desc()
    ).paginate(page=page, per_page=50)
    return render_template('manager/logs.html', logs=logs)