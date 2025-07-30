import os
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from flask import Flask, render_template, request, redirect, url_for, flash, session
from database import db, User, ParkingLot, ParkingSpot, ReserveParkingSpot, ADMIN_USERNAME

app = Flask(__name__)
app.secret_key = os.urandom(24)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///parking.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db.init_app(app)

def setup_database():
    with app.app_context():
        db.drop_all()
        db.create_all()
        admin_user = User(
            username=ADMIN_USERNAME,
            password=generate_password_hash("admin123"),
            role='admin'
        )
        db.session.add(admin_user)
        db.session.commit()
if not os.path.exists('parking.db'):
    setup_database()

def is_logged_in():
    return 'user_id' in session
def is_admin():
    if not is_logged_in():
        return False
    user = User.query.get(session['user_id'])
    return user and user.role == 'admin'

@app.context_processor
def inject_global_functions():
    return dict(is_logged_in=is_logged_in, is_admin=is_admin)

def login_required(f):
    def wrapper(*args, **kwargs):
        if not is_logged_in():
            flash('Please log in to access this page.', 'error')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    wrapper.__name__ = f.__name__
    return wrapper

def admin_required(f):
    def wrapper(*args, **kwargs):
        if not is_admin():
            flash('Admin access is required.', 'error')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    wrapper.__name__ = f.__name__
    return wrapper

@app.route('/')
def home():
    if is_admin():
        return redirect(url_for('admin_dashboard'))
    elif is_logged_in():
        return redirect(url_for('user_dashboard'))
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if is_logged_in():
        return redirect(url_for('home'))
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password, password):
            session['user_id'] = user.id
            if user.role == 'admin':
                flash('Admin logged in successfully.', 'success')
                return redirect(url_for('admin_dashboard'))
            flash('Logged in successfully.', 'success')
            return redirect(url_for('user_dashboard'))
        flash('Invalid username or password.', 'error')
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        if User.query.filter_by(username=username).first():
            flash('Username already exists. Please choose a different one.', 'error')
            return redirect(url_for('register'))
        new_user = User(
            username=username,
            password=generate_password_hash(password),
            role='user'
        )
        db.session.add(new_user)
        db.session.commit()
        flash('Registration successful! Please log in.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/logout')
@login_required
def logout():
    session.pop('user_id', None)
    flash('You have been logged out.', 'success')
    return redirect(url_for('home'))

@app.route('/admin')
@admin_required
def admin_dashboard():
    parking_lots = ParkingLot.query.all()
    users = User.query.filter_by(role='user').all()
    lot_summary = []
    for lot in parking_lots:
        total_spots = lot.maximum_number_of_spots
        occupied_spots = ParkingSpot.query.filter_by(lot_id=lot.id, status='O').count()
        available_spots = total_spots - occupied_spots
        lot_summary.append({
            'name': lot.prime_location_name,
            'total': total_spots,
            'occupied': occupied_spots,
            'available': available_spots,
            'lot_id': lot.id
        })
    return render_template('admin/dashboard.html', lots=parking_lots, users=users, summary=lot_summary)

@app.route('/admin/parking_lots', methods=['GET', 'POST'])
@admin_required
def manage_parking_lots():
    if request.method == 'POST':
        action = request.form.get('action')
        if action == 'add':
            name = request.form['name']
            price = request.form['price']
            address = request.form['address']
            pincode = request.form['pincode']
            max_spots = int(request.form['max_spots'])
            new_lot = ParkingLot(name, price, address, pincode, max_spots)
            db.session.add(new_lot)
            db.session.commit()
            for _ in range(max_spots):
                new_spot = ParkingSpot(lot_id=new_lot.id)
                db.session.add(new_spot)
            db.session.commit()
            flash(f'Parking lot "{name}" created with {max_spots} spots.', 'success')
        elif action == 'edit':
            lot_id = request.form['lot_id']
            lot = ParkingLot.query.get(lot_id)
            if lot:
                lot.prime_location_name = request.form['name']
                lot.price = request.form['price']
                lot.address = request.form['address']
                lot.pin_code = request.form['pincode']
                new_max_spots = int(request.form['max_spots'])
                if new_max_spots < lot.maximum_number_of_spots:
                    occupied_count = ParkingSpot.query.filter_by(lot_id=lot.id, status='O').count()
                    if occupied_count > new_max_spots:
                        flash(f'Cannot reduce spots. {occupied_count} are occupied.', 'error')
                        return redirect(url_for('manage_parking_lots'))
                    spots_to_delete = ParkingSpot.query.filter_by(lot_id=lot.id, status='A').order_by(ParkingSpot.id.desc()).limit(lot.maximum_number_of_spots - new_max_spots).all()
                    for spot in spots_to_delete:
                        db.session.delete(spot)
                elif new_max_spots > lot.maximum_number_of_spots:
                    for _ in range(new_max_spots - lot.maximum_number_of_spots):
                        new_spot = ParkingSpot(lot_id=lot.id)
                        db.session.add(new_spot)
                lot.maximum_number_of_spots = new_max_spots
                db.session.commit()
                flash(f'Parking lot "{lot.prime_location_name}" updated.', 'success')
        elif action == 'delete':
            lot_id = request.form['lot_id']
            lot = ParkingLot.query.get(lot_id)
            if lot:
                occupied_count = ParkingSpot.query.filter_by(lot_id=lot.id, status='O').count()
                if occupied_count > 0:
                    flash('Cannot delete. Some spots are occupied.', 'error')
                else:
                    ParkingSpot.query.filter_by(lot_id=lot.id).delete()
                    db.session.delete(lot)
                    db.session.commit()
                    flash(f'Parking lot "{lot.prime_location_name}" deleted.', 'success')
    lots = ParkingLot.query.all()
    return render_template('admin/manage_parking_lots.html', lots=lots)

@app.route('/admin/parking_lots/<int:lot_id>')
@admin_required
def view_parking_spots(lot_id):
    lot = ParkingLot.query.get_or_404(lot_id)
    spots = ParkingSpot.query.filter_by(lot_id=lot.id).order_by(ParkingSpot.id).all()
    spot_details = []
    for spot in spots:
        is_occupied = (spot.status == 'O')
        info = None
        if is_occupied:
            reserved = ReserveParkingSpot.query.filter_by(spot_id=spot.id, leaving_timestamp=None).first()
            if reserved:
                info = {
                    'username': reserved.user.username,
                    'parked_since': reserved.parking_timestamp.strftime("%Y-%m-%d %H:%M:%S")
                }
        spot_details.append({
            'spot_id': spot.id,
            'is_occupied': is_occupied,
            'info': info
        })
    return render_template('admin/view_parking_spots.html', lot=lot, details=spot_details)

@app.route('/user')
@login_required
def user_dashboard():
    user = User.query.get(session['user_id'])
    current_parking = ReserveParkingSpot.query.filter_by(user_id=user.id, leaving_timestamp=None).first()
    history = ReserveParkingSpot.query.filter_by(user_id=user.id).order_by(ReserveParkingSpot.id.desc()).all()
    available_lots = []
    lots = ParkingLot.query.all()
    for lot in lots:
        occupied = ParkingSpot.query.filter_by(lot_id=lot.id, status='O').count()
        if occupied < lot.maximum_number_of_spots:
            available_lots.append(lot)
    return render_template('user/dashboard.html', user=user, current_parking=current_parking, history=history, available_lots=available_lots)

@app.route('/user/book/<int:lot_id>')
@login_required
def book_spot(lot_id):
    user = User.query.get(session['user_id'])
    if ReserveParkingSpot.query.filter_by(user_id=user.id, leaving_timestamp=None).first():
        flash('You already have a vehicle parked. Please release your spot first.', 'error')
        return redirect(url_for('user_dashboard'))
    available_spot = ParkingSpot.query.filter_by(lot_id=lot_id, status='A').order_by(ParkingSpot.id).first()
    if available_spot:
        available_spot.status = 'O'
        new_reservation = ReserveParkingSpot(spot_id=available_spot.id, user_id=user.id)
        db.session.add(new_reservation)
        db.session.commit()
        flash(f'Spot {available_spot.id} booked successfully!', 'success')
    else:
        flash('No available spots in this lot.', 'error')
    return redirect(url_for('user_dashboard'))

@app.route('/user/release/<int:reservation_id>')
@login_required
def release_spot(reservation_id):
    reservation = ReserveParkingSpot.query.get_or_404(reservation_id)
    if reservation.user_id != session['user_id'] or reservation.leaving_timestamp:
        flash('Unauthorized or invalid action.', 'error')
        return redirect(url_for('user_dashboard'))
    spot = ParkingSpot.query.get(reservation.spot_id)
    lot = spot.parking_lot
    spot.status = 'A'
    reservation.leaving_timestamp = datetime.now()
    duration_s = (reservation.leaving_timestamp - reservation.parking_timestamp).total_seconds()
    cost = max(1, round(duration_s / 3600)) * float(lot.price)
    reservation.parking_cost = cost
    db.session.commit()
    flash(f'Spot released. Your total cost is ₹{cost:.2f}', 'success')
    return redirect(url_for('user_dashboard'))

if __name__ == '__main__':
    app.run(debug=True)