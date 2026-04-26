from datetime import datetime
from app import db

class CreditRecordType:
    INITIAL = 'initial'
    LATE_CANCEL = 'late_cancel'
    LOCK_ABUSE = 'lock_abuse'
    NO_SHOW = 'no_show'
    GOOD_BEHAVIOR = 'good_behavior'
    ADMIN_ADJUST = 'admin_adjust'

class CreditRecord(db.Model):
    __tablename__ = 'credit_records'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    score_change = db.Column(db.Integer, nullable=False)
    score_before = db.Column(db.Integer, nullable=False)
    score_after = db.Column(db.Integer, nullable=False)
    
    record_type = db.Column(db.String(30), nullable=False)
    description = db.Column(db.Text)
    reference_id = db.Column(db.Integer)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'score_change': self.score_change,
            'score_before': self.score_before,
            'score_after': self.score_after,
            'record_type': self.record_type,
            'description': self.description,
            'reference_id': self.reference_id,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }
