from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import JWTManager
from flask_restful import Api
from config import config

db = SQLAlchemy()
jwt = JWTManager()

def create_app(config_name='default'):
    app = Flask(__name__)
    app.config.from_object(config[config_name])
    
    db.init_app(app)
    jwt.init_app(app)
    
    api = Api(app, prefix='/api')
    
    from app.resources.auth import UserLogin, UserRegister
    from app.resources.court import CourtList, CourtDetail
    from app.resources.booking import BookingList, BookingDetail, BookingPayment, BookingCancel
    from app.resources.admin import SpecialDateList, SpecialDateDetail, PriceConfigList, PriceConfigDetail
    from app.resources.slot import AvailableSlots
    
    api.add_resource(UserRegister, '/auth/register')
    api.add_resource(UserLogin, '/auth/login')
    
    api.add_resource(CourtList, '/courts')
    api.add_resource(CourtDetail, '/courts/<int:court_id>')
    
    api.add_resource(AvailableSlots, '/slots/available')
    
    api.add_resource(BookingList, '/bookings')
    api.add_resource(BookingDetail, '/bookings/<int:booking_id>')
    api.add_resource(BookingPayment, '/bookings/<int:booking_id>/pay')
    api.add_resource(BookingCancel, '/bookings/<int:booking_id>/cancel')
    
    api.add_resource(SpecialDateList, '/admin/special-dates')
    api.add_resource(SpecialDateDetail, '/admin/special-dates/<int:date_id>')
    api.add_resource(PriceConfigList, '/admin/price-configs')
    api.add_resource(PriceConfigDetail, '/admin/price-configs/<int:config_id>')
    
    with app.app_context():
        db.create_all()
    
    return app
