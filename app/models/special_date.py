from datetime import datetime
from app import db

class SpecialDateType:
    HOLIDAY = 'holiday'
    MAINTENANCE = 'maintenance'
    SPECIAL = 'special'

class SpecialDate(db.Model):
    __tablename__ = 'special_dates'
    
    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False, unique=True)
    date_type = db.Column(db.String(20), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    
    is_bookable = db.Column(db.Boolean, default=True)
    price_multiplier = db.Column(db.Float, default=1.0)
    
    description = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'date': self.date.isoformat() if self.date else None,
            'date_type': self.date_type,
            'name': self.name,
            'is_bookable': self.is_bookable,
            'price_multiplier': self.price_multiplier,
            'description': self.description
        }
