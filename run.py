import os
import logging
from flask import jsonify
from app import create_app, db
from app.models import User, Court, TimeSlot, SpecialDate, PriceConfig
from app.models.special_date import SpecialDateType
from app.services.scheduler import init_scheduler, shutdown_scheduler
import atexit

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = create_app(os.getenv('FLASK_ENV', 'development'))

@app.route('/')
def index():
    return jsonify({
        'name': 'Court Booking System API',
        'version': '1.0.0',
        'endpoints': {
            'auth': '/api/auth/*',
            'courts': '/api/courts/*',
            'slots': '/api/slots/*',
            'bookings': '/api/bookings/*',
            'admin': '/api/admin/*'
        }
    }), 200

@app.route('/health')
def health():
    return jsonify({'status': 'healthy'}), 200

def init_database():
    with app.app_context():
        db.create_all()
        
        if not User.query.filter_by(username='admin').first():
            admin = User(
                username='admin',
                phone='13800138000',
                is_admin=True,
                credit_score=100
            )
            admin.set_password('admin123')
            db.session.add(admin)
            logger.info('Created default admin user: admin / admin123')
        
        if not Court.query.first():
            courts_data = [
                {'name': '篮球场地A', 'court_type': 'basketball', 'location': '一楼1号场', 'base_price': 100.0, 'capacity': 10},
                {'name': '篮球场地B', 'court_type': 'basketball', 'location': '一楼2号场', 'base_price': 100.0, 'capacity': 10},
                {'name': '羽毛球场地A', 'court_type': 'badminton', 'location': '二楼1号场', 'base_price': 50.0, 'capacity': 4},
                {'name': '羽毛球场地B', 'court_type': 'badminton', 'location': '二楼2号场', 'base_price': 50.0, 'capacity': 4},
                {'name': '羽毛球场地C', 'court_type': 'badminton', 'location': '二楼3号场', 'base_price': 50.0, 'capacity': 4},
                {'name': '网球场地A', 'court_type': 'tennis', 'location': '室外1号场', 'base_price': 150.0, 'capacity': 4},
            ]
            
            for data in courts_data:
                court = Court(**data)
                db.session.add(court)
            logger.info('Created default courts')
        
        from datetime import time
        
        if not TimeSlot.query.first():
            slots_data = []
            
            for day in range(7):
                day_slots = [
                    {'slot_name': '早场', 'start_time': time(8, 0), 'end_time': time(10, 0), 'day_of_week': day},
                    {'slot_name': '上午场', 'start_time': time(10, 0), 'end_time': time(12, 0), 'day_of_week': day},
                    {'slot_name': '下午场', 'start_time': time(14, 0), 'end_time': time(16, 0), 'day_of_week': day},
                    {'slot_name': '晚场', 'start_time': time(18, 0), 'end_time': time(20, 0), 'day_of_week': day},
                    {'slot_name': '夜场', 'start_time': time(20, 0), 'end_time': time(22, 0), 'day_of_week': day},
                ]
                slots_data.extend(day_slots)
            
            for data in slots_data:
                slot = TimeSlot(**data)
                db.session.add(slot)
            logger.info('Created default time slots')
        
        if not PriceConfig.query.first():
            price_configs_data = [
                {'name': '工作日基础价', 'court_type': 'basketball', 'day_of_week': 0, 'price': 100.0, 'priority': 1},
                {'name': '工作日基础价', 'court_type': 'basketball', 'day_of_week': 1, 'price': 100.0, 'priority': 1},
                {'name': '工作日基础价', 'court_type': 'basketball', 'day_of_week': 2, 'price': 100.0, 'priority': 1},
                {'name': '工作日基础价', 'court_type': 'basketball', 'day_of_week': 3, 'price': 100.0, 'priority': 1},
                {'name': '工作日基础价', 'court_type': 'basketball', 'day_of_week': 4, 'price': 100.0, 'priority': 1},
                {'name': '周末加价', 'court_type': 'basketball', 'day_of_week': 5, 'price_multiplier': 1.5, 'priority': 2},
                {'name': '周末加价', 'court_type': 'basketball', 'day_of_week': 6, 'price_multiplier': 1.5, 'priority': 2},
                {'name': '夜场加价', 'court_type': 'basketball', 'day_of_week': None, 'price_multiplier': 1.2, 'priority': 3},
            ]
            
            for data in price_configs_data:
                config = PriceConfig(**data)
                db.session.add(config)
            logger.info('Created default price configs')
        
        db.session.commit()
        logger.info('Database initialized successfully')

if __name__ == '__main__':
    init_database()
    
    with app.app_context():
        init_scheduler(app)
    
    atexit.register(shutdown_scheduler)
    
    logger.info('Starting Court Booking System...')
    logger.info('Admin credentials: admin / admin123')
    logger.info('API available at: http://localhost:5000')
    
    app.run(host='0.0.0.0', port=5000, debug=True, use_reloader=False)
