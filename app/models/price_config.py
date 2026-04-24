from datetime import datetime
from app import db

class PriceConfig(db.Model):
    __tablename__ = 'price_configs'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    court_type = db.Column(db.String(50), nullable=False)
    
    day_of_week = db.Column(db.Integer)
    slot_id = db.Column(db.Integer, db.ForeignKey('time_slots.id'))
    
    price = db.Column(db.Float, nullable=False)
    price_multiplier = db.Column(db.Float, default=1.0)
    
    is_active = db.Column(db.Boolean, default=True)
    priority = db.Column(db.Integer, default=0)
    
    description = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'court_type': self.court_type,
            'day_of_week': self.day_of_week,
            'slot_id': self.slot_id,
            'price': self.price,
            'price_multiplier': self.price_multiplier,
            'is_active': self.is_active,
            'priority': self.priority,
            'description': self.description
        }
