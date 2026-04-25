from datetime import datetime
from app import db

class NotificationType:
    WECHAT = 'wechat'
    SMS = 'sms'

class NotificationStatus:
    PENDING = 'pending'
    SENT = 'sent'
    FAILED = 'failed'

class Notification(db.Model):
    __tablename__ = 'notifications'
    
    id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(db.Integer, db.ForeignKey('bookings.id'), nullable=False)
    
    notification_type = db.Column(db.String(20), nullable=False)
    status = db.Column(db.String(20), default=NotificationStatus.PENDING)
    
    recipient = db.Column(db.String(100), nullable=False)
    content = db.Column(db.Text, nullable=False)
    
    sent_at = db.Column(db.DateTime)
    error_message = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'booking_id': self.booking_id,
            'notification_type': self.notification_type,
            'status': self.status,
            'recipient': self.recipient,
            'content': self.content,
            'sent_at': self.sent_at.isoformat() if self.sent_at else None,
            'error_message': self.error_message,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }
