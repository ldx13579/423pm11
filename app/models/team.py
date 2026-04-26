from datetime import datetime, date, timedelta
from app import db

class TeamInvitationStatus:
    OPEN = 'open'
    MATCHED = 'matched'
    CANCELLED = 'cancelled'
    EXPIRED = 'expired'

class TeamMemberStatus:
    JOINED = 'joined'
    CONFIRMED = 'confirmed'
    CANCELLED = 'cancelled'
    REJECTED = 'rejected'

class TeamInvitation(db.Model):
    __tablename__ = 'team_invitations'
    
    id = db.Column(db.Integer, primary_key=True)
    creator_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    court_type = db.Column(db.String(50), nullable=False)
    preferred_date = db.Column(db.Date, nullable=False)
    preferred_time_start = db.Column(db.Time)
    preferred_time_end = db.Column(db.Time)
    
    target_players_count = db.Column(db.Integer, default=4)
    current_players_count = db.Column(db.Integer, default=1)
    
    status = db.Column(db.String(20), default=TeamInvitationStatus.OPEN, nullable=False)
    
    matched_booking_id = db.Column(db.Integer, db.ForeignKey('bookings.id'))
    matched_court_id = db.Column(db.Integer, db.ForeignKey('courts.id'))
    matched_slot_id = db.Column(db.Integer, db.ForeignKey('time_slots.id'))
    matched_date = db.Column(db.Date)
    
    description = db.Column(db.Text)
    skill_level = db.Column(db.String(20))
    
    expires_at = db.Column(db.DateTime, nullable=False)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    members = db.relationship('TeamMember', backref='invitation', lazy='dynamic')
    
    def is_expired(self):
        if self.status != TeamInvitationStatus.OPEN:
            return False
        return datetime.utcnow() > self.expires_at
    
    def can_join(self, user_id):
        if user_id == self.creator_id:
            return False
        if self.status != TeamInvitationStatus.OPEN:
            return False
        if self.is_expired():
            return False
        if self.current_players_count >= self.target_players_count:
            return False
        
        existing_member = TeamMember.query.filter_by(
            invitation_id=self.id,
            user_id=user_id
        ).first()
        if existing_member and existing_member.status not in [TeamMemberStatus.CANCELLED, TeamMemberStatus.REJECTED]:
            return False
        
        return True
    
    def to_dict(self, include_members=False):
        from app.models import User, Court, TimeSlot, Booking
        
        result = {
            'id': self.id,
            'creator_id': self.creator_id,
            'court_type': self.court_type,
            'preferred_date': self.preferred_date.isoformat() if self.preferred_date else None,
            'preferred_time_start': str(self.preferred_time_start) if self.preferred_time_start else None,
            'preferred_time_end': str(self.preferred_time_end) if self.preferred_time_end else None,
            'target_players_count': self.target_players_count,
            'current_players_count': self.current_players_count,
            'status': self.status,
            'matched_booking_id': self.matched_booking_id,
            'matched_court_id': self.matched_court_id,
            'matched_slot_id': self.matched_slot_id,
            'matched_date': self.matched_date.isoformat() if self.matched_date else None,
            'description': self.description,
            'skill_level': self.skill_level,
            'expires_at': self.expires_at.isoformat() if self.expires_at else None,
            'is_expired': self.is_expired(),
            'created_at': self.created_at.isoformat() if self.created_at else None
        }
        
        creator = User.query.get(self.creator_id)
        if creator:
            result['creator'] = {
                'id': creator.id,
                'username': creator.username
            }
        
        if self.matched_court_id:
            court = Court.query.get(self.matched_court_id)
            if court:
                result['matched_court'] = court.to_dict()
        
        if self.matched_slot_id:
            slot = TimeSlot.query.get(self.matched_slot_id)
            if slot:
                result['matched_slot'] = slot.to_dict()
        
        if include_members:
            members = TeamMember.query.filter_by(invitation_id=self.id).all()
            result['members'] = [m.to_dict() for m in members]
        
        return result

class TeamMember(db.Model):
    __tablename__ = 'team_members'
    
    id = db.Column(db.Integer, primary_key=True)
    invitation_id = db.Column(db.Integer, db.ForeignKey('team_invitations.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    status = db.Column(db.String(20), default=TeamMemberStatus.JOINED, nullable=False)
    
    joined_at = db.Column(db.DateTime, default=datetime.utcnow)
    confirmed_at = db.Column(db.DateTime)
    cancelled_at = db.Column(db.DateTime)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self):
        from app.models import User
        
        result = {
            'id': self.id,
            'invitation_id': self.invitation_id,
            'user_id': self.user_id,
            'status': self.status,
            'joined_at': self.joined_at.isoformat() if self.joined_at else None,
            'confirmed_at': self.confirmed_at.isoformat() if self.confirmed_at else None,
            'cancelled_at': self.cancelled_at.isoformat() if self.cancelled_at else None,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }
        
        user = User.query.get(self.user_id)
        if user:
            result['user'] = {
                'id': user.id,
                'username': user.username
            }
        
        return result
