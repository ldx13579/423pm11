from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from app import db
from app.models.point import PointHistory, PointType
from app.models.member import get_member_level

class User(db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)
    phone = db.Column(db.String(20), unique=True, nullable=False)
    wechat_openid = db.Column(db.String(100), unique=True)
    
    credit_score = db.Column(db.Integer, default=100)
    points_current = db.Column(db.Integer, default=0)
    points_total_earned = db.Column(db.Integer, default=0)
    
    is_admin = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    bookings = db.relationship('Booking', backref='user', lazy='dynamic')
    credit_records = db.relationship('CreditRecord', backref='user', lazy='dynamic')
    point_histories = db.relationship('PointHistory', backref='user', lazy='dynamic')
    user_coupons = db.relationship('UserCoupon', backref='user', lazy='dynamic')
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def add_points(self, points, description='', reference_id=None, reference_type=None):
        if points <= 0:
            return False
        
        points_before = self.points_current
        points_after = points_before + points
        total_earned_before = self.points_total_earned
        total_earned_after = total_earned_before + points
        
        self.points_current = points_after
        self.points_total_earned = total_earned_after
        
        history = PointHistory(
            user_id=self.id,
            points_change=points,
            points_before=points_before,
            points_after=points_after,
            history_type=PointType.EARN,
            description=description,
            reference_id=reference_id,
            reference_type=reference_type
        )
        
        db.session.add(history)
        return True
    
    def deduct_points(self, points, description='', reference_id=None, reference_type=None, history_type=None):
        if points <= 0:
            return False
        if self.points_current < points:
            return False
        
        points_before = self.points_current
        points_after = points_before - points
        
        self.points_current = points_after
        
        history = PointHistory(
            user_id=self.id,
            points_change=-points,
            points_before=points_before,
            points_after=points_after,
            history_type=history_type or PointType.SPEND,
            description=description,
            reference_id=reference_id,
            reference_type=reference_type
        )
        
        db.session.add(history)
        return True
    
    def get_member_level(self):
        return get_member_level(self.points_total_earned)
    
    def to_dict(self, include_points=False):
        result = {
            'id': self.id,
            'username': self.username,
            'phone': self.phone,
            'wechat_openid': self.wechat_openid,
            'credit_score': self.credit_score,
            'is_admin': self.is_admin,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }
        
        if include_points:
            result['points_current'] = self.points_current
            result['points_total_earned'] = self.points_total_earned
            
            level_code, level_config = self.get_member_level()
            result['member_level'] = {
                'code': level_code,
                'name': level_config['name'],
                'min_points': level_config['min_points'],
                'discount_rate': level_config['discount_rate']
            }
        
        return result
