from flask import Blueprint, render_template, request
from flask_login import current_user
from app.extensions import db
from app.models import Tour, Destination, Favorite

main = Blueprint('main', __name__)


@main.route('/')
def index():
    hot_tours = Tour.query.filter_by(
        is_hot=True, is_active=True
    ).limit(6).all()
    return render_template('index.html', hot_tours=hot_tours)


@main.route('/tours')
def tours():
    # Фильтры из строки запроса
    country     = request.args.get('country', '').strip()
    min_price   = request.args.get('min_price', type=int)
    max_price   = request.args.get('max_price', type=int)
    stars       = request.args.get('stars', type=int)
    meal_type   = request.args.get('meal_type', '').strip()
    duration    = request.args.get('duration', type=int)

    query = Tour.query.join(Destination).filter(Tour.is_active == True)

    if country:
        query = query.filter(Destination.country.ilike(f'%{country}%'))
    if min_price:
        query = query.filter(Tour.price_rub >= min_price)
    if max_price:
        query = query.filter(Tour.price_rub <= max_price)
    if stars:
        query = query.filter(Tour.hotel_stars == stars)
    if meal_type:
        query = query.filter(Tour.meal_type == meal_type)
    if duration:
        query = query.filter(
            (Tour.return_date - Tour.departure_date) == duration
        )

    tours_list = query.order_by(Tour.departure_date).all()

    # Для фильтра стран
    destinations = Destination.query.filter_by(is_active=True).all()

    # Избранное текущего пользователя
    favorite_ids = set()
    if current_user.is_authenticated:
        favs = Favorite.query.filter_by(user_id=current_user.id).all()
        favorite_ids = {f.tour_id for f in favs}

    return render_template('tours/list.html',tours=tours_list,destinations=destinations,favorite_ids=favorite_ids)


@main.route('/tours/<int:tour_id>')
def tour_detail(tour_id):
    tour = db.session.get(Tour, tour_id)
    if not tour or not tour.is_active:
        return render_template('errors/404.html'), 404

    is_favorite = False
    if current_user.is_authenticated:
        is_favorite = Favorite.query.filter_by(
            user_id=current_user.id, tour_id=tour_id
        ).first() is not None

    return render_template('tours/detail.html',tour=tour,is_favorite=is_favorite)