from datetime import datetime, date
from app import db

class PointType:
    EARN = 'earn'
    SPEND = 'spend'
    EXPIRE = 'expire'
    ADMIN_GRANT = 'admin_grant'
    ADMIN_DEDUCT = 'admin_deduct'

class PointHistory(db.Model):
    __tablename__ = 'point_histories'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    points_change = db.Column(db.Integer, nullable=False)
    points_before = db.Column(db.Integer, nullable=False)
    points_after = db.Column(db.Integer, nullable=False)
    
    history_type = db.Column(db.String(30), nullable=False)
    description = db.Column(db.Text)
    reference_id = db.Column(db.Integer)
    reference_type = db.Column(db.String(50))
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'points_change': self.points_change,
            'points_before': self.points_before,
            'points_after': self.points_after,
            'history_type': self.history_type,
            'description': self.description,
            'reference_id': self.reference_id,
            'reference_type': self.reference_type,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }

class Coupon(db.Model):
    __tablename__ = 'coupons'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    code = db.Column(db.String(50), unique=True, nullable=False)
    
    discount_type = db.Column(db.String(20), nullable=False)
    discount_value = db.Column(db.Float, nullable=False)
    min_order_value = db.Column(db.Float, default=0)
    
    max_discount_amount = db.Column(db.Float)
    
    valid_from = db.Column(db.DateTime, nullable=False)
    valid_to = db.Column(db.DateTime, nullable=False)
    
    total_quantity = db.Column(db.Integer, default=1)
    used_quantity = db.Column(db.Integer, default=0)
    per_user_limit = db.Column(db.Integer)
    
    applicable_court_types = db.Column(db.Text)
    is_active = db.Column(db.Boolean, default=True)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    user_coupons = db.relationship('UserCoupon', backref='coupon', lazy='dynamic')
    
    def is_valid(self, user_id=None):
        now = datetime.utcnow()
        if not self.is_active:
            return False
        if now < self.valid_from or now > self.valid_to:
            return False
        if self.used_quantity >= self.total_quantity:
            return False
        return True
    
    def get_applicable_court_types(self):
        if not self.applicable_court_types:
            return []
        try:
            import json
            return json.loads(self.applicable_court_types)
        except:
            return [t.strip() for t in self.applicable_court_types.split(',')]
    
    def calculate_discount(self, original_price):
        if original_price < self.min_order_value:
            return 0
        
        if self.discount_type == 'fixed':
            discount = min(self.discount_value, original_price)
            if self.max_discount_amount:
                discount = min(discount, self.max_discount_amount)
            return discount
        
        elif self.discount_type == 'percentage':
            discount = original_price * (1 - self.discount_value / 100)
            if self.max_discount_amount:
                discount = min(discount, self.max_discount_amount)
            return discount
        
        return 0
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'code': self.code,
            'discount_type': self.discount_type,
            'discount_value': self.discount_value,
            'min_order_value': self.min_order_value,
            'max_discount_amount': self.max_discount_amount,
            'valid_from': self.valid_from.isoformat() if self.valid_from else None,
            'valid_to': self.valid_to.isoformat() if self.valid_to else None,
            'total_quantity': self.total_quantity,
            'used_quantity': self.used_quantity,
            'per_user_limit': self.per_user_limit,
            'applicable_court_types': self.get_applicable_court_types(),
            'is_active': self.is_active,
            'is_valid': self.is_valid(),
            'created_at': self.created_at.isoformat() if self.created_at else None
        }

class UserCouponStatus:
    UNUSED = 'unused'
    USED = 'used'
    EXPIRED = 'expired'
    LOCKED = 'locked'

class UserCoupon(db.Model):
    __tablename__ = 'user_coupons'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    coupon_id = db.Column(db.Integer, db.ForeignKey('coupons.id'), nullable=False)
    
    status = db.Column(db.String(20), default=UserCouponStatus.UNUSED, nullable=False)
    
    used_at = db.Column(db.DateTime)
    used_for_booking_id = db.Column(db.Integer, db.ForeignKey('bookings.id'))
    
    locked_at = db.Column(db.DateTime)
    locked_for_booking_id = db.Column(db.Integer)
    
    acquired_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def is_valid(self):
        if self.status != UserCouponStatus.UNUSED:
            return False
        
        coupon = Coupon.query.get(self.coupon_id)
        if not coupon:
            return False
        
        return coupon.is_valid()
    
    def to_dict(self):
        coupon = Coupon.query.get(self.coupon_id)
        result = {
            'id': self.id,
            'user_id': self.user_id,
            'coupon_id': self.coupon_id,
            'status': self.status,
            'used_at': self.used_at.isoformat() if self.used_at else None,
            'used_for_booking_id': self.used_for_booking_id,
            'acquired_at': self.acquired_at.isoformat() if self.acquired_at else None,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }
        
        if coupon:
            result['coupon'] = coupon.to_dict()
        
        return result

class CouponRedeem(db.Model):
    __tablename__ = 'coupon_redeems'
    
    id = db.Column(db.Integer, primary_key=True)
    coupon_id = db.Column(db.Integer, db.ForeignKey('coupons.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    user_coupon_id = db.Column(db.Integer, db.ForeignKey('user_coupons.id'))
    
    points_used = db.Column(db.Integer, default=0)
    
    redeemed_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'coupon_id': self.coupon_id,
            'user_id': self.user_id,
            'user_coupon_id': self.user_coupon_id,
            'points_used': self.points_used,
            'redeemed_at': self.redeemed_at.isoformat() if self.redeemed_at else None
        }
