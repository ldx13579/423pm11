from datetime import datetime
from app import db

class TimeSlot(db.Model):
    __tablename__ = 'time_slots'
    
    id = db.Column(db.Integer, primary_key=True)
    slot_name = db.Column(db.String(50), nullable=False)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    day_of_week = db.Column(db.Integer, nullable=False)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    bookings = db.relationship('Booking', backref='slot', lazy='dynamic')
    
    def to_dict(self):
        return {
            'id': self.id,
            'slot_name': self.slot_name,
            'start_time': str(self.start_time),
            'end_time': str(self.end_time),
            'day_of_week': self.day_of_week,
            'is_active': self.is_active
        }
