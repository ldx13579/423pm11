import os
from datetime import timedelta

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'court-booking-secret-key-2024'
    
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        'sqlite:///' + os.path.join(os.path.abspath(os.path.dirname(__file__)), 'court_booking.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    JWT_SECRET_KEY = os.environ.get('JWT_SECRET_KEY') or 'jwt-secret-key-2024'
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=24)
    
    BOOKING_LOCK_MINUTES = 15
    FREE_CANCEL_HOURS = 2
    
    CREDIT_SCORE_DEFAULT = 100
    CREDIT_SCORE_PENALTY_LATE_CANCEL = 10
    
    WECHAT_APP_ID = os.environ.get('WECHAT_APP_ID') or ''
    WECHAT_APP_SECRET = os.environ.get('WECHAT_APP_SECRET') or ''
    WECHAT_TEMPLATE_ID = os.environ.get('WECHAT_TEMPLATE_ID') or ''
    
    SMS_ACCESS_KEY = os.environ.get('SMS_ACCESS_KEY') or ''
    SMS_SECRET_KEY = os.environ.get('SMS_SECRET_KEY') or ''
    SMS_SIGN_NAME = os.environ.get('SMS_SIGN_NAME') or ''
    SMS_TEMPLATE_CODE = os.environ.get('SMS_TEMPLATE_CODE') or ''

class DevelopmentConfig(Config):
    DEBUG = True

class ProductionConfig(Config):
    DEBUG = False

config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig
}
