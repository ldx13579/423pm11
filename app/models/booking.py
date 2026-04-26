from datetime import datetime, timedelta
from app import db

class BookingStatus:
    LOCKED = 'locked'
    PAID = 'paid'
    CANCELLED = 'cancelled'
    COMPLETED = 'completed'
    EXPIRED = 'expired'

class Booking(db.Model):
    __tablename__ = 'bookings'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    court_id = db.Column(db.Integer, db.ForeignKey('courts.id'), nullable=False)
    slot_id = db.Column(db.Integer, db.ForeignKey('time_slots.id'), nullable=False)
    
    booking_date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(20), default=BookingStatus.LOCKED, nullable=False)
    
    price = db.Column(db.Float, nullable=False)
    entry_code = db.Column(db.String(20), unique=True)
    
    locked_at = db.Column(db.DateTime, default=datetime.utcnow)
    paid_at = db.Column(db.DateTime)
    cancelled_at = db.Column(db.DateTime)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    notifications = db.relationship('Notification', backref='booking', lazy='dynamic')
    
    def is_expired(self, lock_minutes=15):
        if self.status != BookingStatus.LOCKED:
            return False
        if not self.locked_at:
            return False
        return datetime.utcnow() - self.locked_at > timedelta(minutes=lock_minutes)
    
    def can_cancel_free(self, free_cancel_hours=2):
        if self.status != BookingStatus.PAID:
            return False
        if not self.booking_date:
            return False
        
        slot = TimeSlot.query.get(self.slot_id)
        if not slot:
            return False
        
        booking_datetime = datetime.combine(self.booking_date, slot.start_time)
        return datetime.utcnow() + timedelta(hours=free_cancel_hours) <= booking_datetime
    
    def to_dict(self, include_relations=False):
        result = {
            'id': self.id,
            'user_id': self.user_id,
            'court_id': self.court_id,
            'slot_id': self.slot_id,
            'booking_date': self.booking_date.isoformat() if self.booking_date else None,
            'status': self.status,
            'status_text': self._get_status_text(),
            'price': self.price,
            'entry_code': self.entry_code,
            'locked_at': self.locked_at.isoformat() if self.locked_at else None,
            'paid_at': self.paid_at.isoformat() if self.paid_at else None,
            'cancelled_at': self.cancelled_at.isoformat() if self.cancelled_at else None,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }
        
        if include_relations:
            if hasattr(self, 'court') and self.court:
                result['court'] = self.court.to_dict()
            if hasattr(self, 'slot') and self.slot:
                result['slot'] = self.slot.to_dict()
        
        return result
    
    def _get_status_text(self):
        status_map = {
            BookingStatus.LOCKED: '已锁定（待支付）',
            BookingStatus.PAID: '已支付（预约成功）',
            BookingStatus.CANCELLED: '已取消',
            BookingStatus.COMPLETED: '已完成',
            BookingStatus.EXPIRED: '已过期（锁定超时）'
        }
        return status_map.get(self.status, self.status)

from app.models.slot import TimeSlot
