from datetime import datetime, timezone
from flask_login import UserMixin
from app.extensions import db


class User(UserMixin, db.Model):
    __tablename__ = 'users'

    id                 = db.Column(db.Integer, primary_key=True)
    email              = db.Column(db.String(254), unique=True, nullable=False)
    password_hash      = db.Column(db.String(128), nullable=False)
    full_name          = db.Column(db.String(100), nullable=False)
    phone              = db.Column(db.String(20), unique=True)
    birth_date         = db.Column(db.Date)
    role               = db.Column(db.String(10), nullable=False, default='user')
    is_active          = db.Column(db.Boolean, nullable=False, default=True)
    failed_login_count = db.Column(db.SmallInteger, nullable=False, default=0)
    locked_until       = db.Column(db.DateTime(timezone=True))
    otp_code           = db.Column(db.String(6))
    otp_expires_at     = db.Column(db.DateTime(timezone=True))
    created_at         = db.Column(db.DateTime(timezone=True),
                                default=lambda: datetime.now(timezone.utc))

    bookings = db.relationship('Booking', back_populates='user', foreign_keys='Booking.user_id',lazy='dynamic')
    favorites  = db.relationship('Favorite',  back_populates='user',
                                lazy='dynamic')
    audit_logs = db.relationship('AuditLog',  back_populates='user',
                                lazy='dynamic')

    def is_locked(self):
        if self.locked_until and self.locked_until > datetime.now(timezone.utc):
            return True
        return False

    def __repr__(self):
        return f'<User {self.email}>'


class Destination(db.Model):
    __tablename__ = 'destinations'

    id          = db.Column(db.Integer, primary_key=True)
    country     = db.Column(db.String(100), nullable=False)
    city        = db.Column(db.String(100), nullable=False)
    resort      = db.Column(db.String(100))
    description = db.Column(db.Text)
    is_active   = db.Column(db.Boolean, nullable=False, default=True)

    tours = db.relationship('Tour', back_populates='destination', lazy='dynamic')

    def __repr__(self):
        return f'<Destination {self.country}, {self.city}>'


class Tour(db.Model):
    __tablename__ = 'tours'

    id             = db.Column(db.Integer, primary_key=True)
    destination_id = db.Column(db.Integer, db.ForeignKey('destinations.id'),
                                nullable=False)
    title          = db.Column(db.String(200), nullable=False)
    description    = db.Column(db.Text)
    hotel_name     = db.Column(db.String(150))
    hotel_stars    = db.Column(db.SmallInteger)
    meal_type      = db.Column(db.String(10))
    departure_date = db.Column(db.Date, nullable=False)
    return_date    = db.Column(db.Date, nullable=False)
    price_rub      = db.Column(db.Numeric(10, 2), nullable=False)
    is_hot         = db.Column(db.Boolean, nullable=False, default=False)
    discount_pct   = db.Column(db.SmallInteger, default=0)
    total_seats    = db.Column(db.SmallInteger, nullable=False)
    booked_seats   = db.Column(db.SmallInteger, nullable=False, default=0)
    has_insurance  = db.Column(db.Boolean, nullable=False, default=True)
    has_transfer   = db.Column(db.Boolean, nullable=False, default=True)
    image_filename = db.Column(db.String(255))
    is_active      = db.Column(db.Boolean, nullable=False, default=True)
    created_by     = db.Column(db.Integer, db.ForeignKey('users.id'),
                                nullable=False)
    created_at     = db.Column(db.DateTime(timezone=True),
                            default=lambda: datetime.now(timezone.utc))
    updated_at     = db.Column(db.DateTime(timezone=True),
                            default=lambda: datetime.now(timezone.utc),
                            onupdate=lambda: datetime.now(timezone.utc))

    destination = db.relationship('Destination', back_populates='tours')
    bookings    = db.relationship('Booking',  back_populates='tour',
                                lazy='dynamic')
    favorites   = db.relationship('Favorite', back_populates='tour',
                                lazy='dynamic')

    @property
    def available_seats(self):
        return self.total_seats - self.booked_seats

    @property
    def discounted_price(self):
        if self.discount_pct:
            from decimal import Decimal
            return self.price_rub * (1 - Decimal(self.discount_pct) / 100)
        return self.price_rub

    @property
    def duration_days(self):
        return (self.return_date - self.departure_date).days

    def __repr__(self):
        return f'<Tour {self.title}>'


class Booking(db.Model):
    __tablename__ = 'bookings'

    id           = db.Column(db.Integer, primary_key=True)
    user_id      = db.Column(db.Integer, db.ForeignKey('users.id'),
                            nullable=False)
    tour_id      = db.Column(db.Integer, db.ForeignKey('tours.id'),
                            nullable=False)
    order_number = db.Column(db.String(20), unique=True, nullable=False)
    num_persons  = db.Column(db.SmallInteger, nullable=False, default=1)
    total_price  = db.Column(db.Numeric(10, 2), nullable=False)
    with_insurance = db.Column(db.Boolean, nullable=False, default=False)
    with_transfer  = db.Column(db.Boolean, nullable=False, default=False)
    status       = db.Column(db.String(20), nullable=False, default='pending')
    notes        = db.Column(db.Text)
    booked_at    = db.Column(db.DateTime(timezone=True),
                            default=lambda: datetime.now(timezone.utc))
    updated_at   = db.Column(db.DateTime(timezone=True),
                            default=lambda: datetime.now(timezone.utc),
                            onupdate=lambda: datetime.now(timezone.utc))
    updated_by   = db.Column(db.Integer, db.ForeignKey('users.id'))

    user = db.relationship('User', back_populates='bookings',foreign_keys=[user_id])
    tour      = db.relationship('Tour', back_populates='bookings')
    travelers = db.relationship('BookingTraveler', back_populates='booking',
                                cascade='all, delete-orphan')

    def __repr__(self):
        return f'<Booking {self.order_number}>'


class BookingTraveler(db.Model):
    __tablename__ = 'booking_travelers'

    id              = db.Column(db.Integer, primary_key=True)
    booking_id      = db.Column(db.Integer, db.ForeignKey('bookings.id',
                                ondelete='CASCADE'), nullable=False)
    full_name       = db.Column(db.String(150), nullable=False)
    birth_date      = db.Column(db.Date, nullable=False)
    passport_series = db.Column(db.String(10))
    passport_number = db.Column(db.String(20))
    passport_issued = db.Column(db.Date)
    is_lead         = db.Column(db.Boolean, nullable=False, default=False)

    booking = db.relationship('Booking', back_populates='travelers')

    def __repr__(self):
        return f'<Traveler {self.full_name}>'


class Favorite(db.Model):
    __tablename__ = 'favorites'

    id       = db.Column(db.Integer, primary_key=True)
    user_id  = db.Column(db.Integer, db.ForeignKey('users.id',ondelete='CASCADE'), nullable=False)
    tour_id  = db.Column(db.Integer, db.ForeignKey('tours.id',ondelete='CASCADE'), nullable=False)
    added_at = db.Column(db.DateTime(timezone=True),default=lambda: datetime.now(timezone.utc))

    __table_args__ = (db.UniqueConstraint('user_id', 'tour_id'),)

    user = db.relationship('User', back_populates='favorites')
    tour = db.relationship('Tour', back_populates='favorites')


class AuditLog(db.Model):
    __tablename__ = 'audit_logs'

    id          = db.Column(db.BigInteger, primary_key=True)
    user_id     = db.Column(db.Integer, db.ForeignKey('users.id',ondelete='SET NULL'))
    action      = db.Column(db.String(64), nullable=False)
    entity_type = db.Column(db.String(32))
    entity_id   = db.Column(db.Integer)
    details     = db.Column(db.Text)
    ip_address  = db.Column(db.String(45))
    created_at  = db.Column(db.DateTime(timezone=True),
                            default=lambda: datetime.now(timezone.utc))

    user = db.relationship('User', back_populates='audit_logs')

    def __repr__(self):
        return f'<AuditLog {self.action}>'