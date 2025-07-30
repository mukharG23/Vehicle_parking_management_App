from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()
ADMIN_USERNAME = 'admin'

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), default='user')
    def __init__(self, username, password, role='user'):
        self.username = username
        self.password = password
        self.role = role
class ParkingLot(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    prime_location_name = db.Column(db.String(100), nullable=False)
    price = db.Column(db.Float, nullable=False)
    address = db.Column(db.String(200))
    pin_code = db.Column(db.String(10))
    maximum_number_of_spots = db.Column(db.Integer, nullable=False)
    parking_spots = db.relationship('ParkingSpot', backref='parking_lot', lazy=True, cascade="all, delete")
    def __init__(self, name, price, address, pincode, max_spots):
        self.prime_location_name = name
        self.price = price
        self.address = address
        self.pin_code = pincode
        self.maximum_number_of_spots = max_spots
class ParkingSpot(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    lot_id = db.Column(db.Integer, db.ForeignKey('parking_lot.id'), nullable=False)
    status = db.Column(db.String(1), default='A')
    reservations = db.relationship('ReserveParkingSpot', backref='parking_spot', lazy=True, cascade="all, delete")
    def __init__(self, lot_id):
        self.lot_id = lot_id
class ReserveParkingSpot(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    spot_id = db.Column(db.Integer, db.ForeignKey('parking_spot.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    parking_timestamp = db.Column(db.DateTime, default=datetime.now)
    leaving_timestamp = db.Column(db.DateTime, nullable=True)
    parking_cost = db.Column(db.Float, nullable=True)
    user = db.relationship('User', backref=db.backref('reservations', lazy=True))
    def __init__(self, spot_id, user_id):
        self.spot_id = spot_id
        self.user_id = user_id