from datetime import datetime, date, time, timedelta
from app import db

class CoachStatus:
    ACTIVE = 'active'
    INACTIVE = 'inactive'
    ON_LEAVE = 'on_leave'

class CoachSpecialty:
    BASKETBALL = 'basketball'
    BADMINTON = 'badminton'
    TENNIS = 'tennis'
    SWIMMING = 'swimming'
    FITNESS = 'fitness'
    YOGA = 'yoga'
    TABLE_TENNIS = 'table_tennis'
    VOLLEYBALL = 'volleyball'

class Coach(db.Model):
    __tablename__ = 'coaches'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), unique=True, nullable=True)
    
    name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    avatar = db.Column(db.String(500))
    
    specialty = db.Column(db.String(50), nullable=False)
    description = db.Column(db.Text)
    experience_years = db.Column(db.Integer, default=0)
    
    certifications = db.Column(db.Text)
    achievements = db.Column(db.Text)
    
    hourly_rate = db.Column(db.Float, nullable=False)
    rating = db.Column(db.Float, default=5.0)
    review_count = db.Column(db.Integer, default=0)
    
    status = db.Column(db.String(20), default=CoachStatus.ACTIVE, nullable=False)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    schedules = db.relationship('CoachSchedule', backref='coach', lazy='dynamic')
    bookings = db.relationship('CoachBooking', backref='coach', lazy='dynamic')
    reviews = db.relationship('CoachReview', backref='coach', lazy='dynamic')
    
    def calculate_rating(self):
        from sqlalchemy import func
        
        result = db.session.query(
            func.count(CoachReview.id).label('count'),
            func.avg(CoachReview.rating).label('avg_rating')
        ).filter(
            CoachReview.coach_id == self.id
        ).first()
        
        count = result.count or 0
        avg_rating = result.avg_rating or 5.0
        
        return {
            'count': count,
            'rating': round(avg_rating, 1)
        }
    
    def refresh_rating(self):
        stats = self.calculate_rating()
        self.review_count = stats['count']
        self.rating = stats['rating']
        return stats
    
    def to_dict(self, include_details=False, calculate_rating=False):
        if calculate_rating:
            stats = self.calculate_rating()
            rating = stats['rating']
            review_count = stats['count']
        else:
            rating = self.rating
            review_count = self.review_count
        
        result = {
            'id': self.id,
            'user_id': self.user_id,
            'name': self.name,
            'phone': self.phone,
            'avatar': self.avatar,
            'specialty': self.specialty,
            'description': self.description,
            'experience_years': self.experience_years,
            'hourly_rate': self.hourly_rate,
            'rating': rating,
            'review_count': review_count,
            'status': self.status,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }
        
        if include_details:
            result['certifications'] = self.certifications
            result['achievements'] = self.achievements
        
        return result

class CoachScheduleStatus:
    AVAILABLE = 'available'
    BOOKED = 'booked'
    UNAVAILABLE = 'unavailable'
    ON_LEAVE = 'on_leave'

class CoachSchedule(db.Model):
    __tablename__ = 'coach_schedules'
    
    id = db.Column(db.Integer, primary_key=True)
    coach_id = db.Column(db.Integer, db.ForeignKey('coaches.id'), nullable=False)
    
    day_of_week = db.Column(db.Integer)
    schedule_date = db.Column(db.Date)
    
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    
    status = db.Column(db.String(20), default=CoachScheduleStatus.AVAILABLE, nullable=False)
    
    custom_rate = db.Column(db.Float)
    
    is_recurring = db.Column(db.Boolean, default=False)
    recurring_weeks = db.Column(db.Integer, default=1)
    
    note = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    bookings = db.relationship('CoachBooking', backref='schedule', lazy='dynamic')
    
    def get_effective_rate(self):
        if self.custom_rate is not None:
            return self.custom_rate
        coach = Coach.query.get(self.coach_id)
        return coach.hourly_rate if coach else 0
    
    def to_dict(self):
        result = {
            'id': self.id,
            'coach_id': self.coach_id,
            'day_of_week': self.day_of_week,
            'schedule_date': self.schedule_date.isoformat() if self.schedule_date else None,
            'start_time': str(self.start_time),
            'end_time': str(self.end_time),
            'status': self.status,
            'custom_rate': self.custom_rate,
            'effective_rate': self.get_effective_rate(),
            'is_recurring': self.is_recurring,
            'recurring_weeks': self.recurring_weeks,
            'note': self.note,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }
        
        return result

class CoachBookingStatus:
    LOCKED = 'locked'
    CONFIRMED = 'confirmed'
    PAID = 'paid'
    CANCELLED = 'cancelled'
    COMPLETED = 'completed'
    EXPIRED = 'expired'

class CoachBooking(db.Model):
    __tablename__ = 'coach_bookings'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    coach_id = db.Column(db.Integer, db.ForeignKey('coaches.id'), nullable=False)
    schedule_id = db.Column(db.Integer, db.ForeignKey('coach_schedules.id'))
    
    court_booking_id = db.Column(db.Integer, db.ForeignKey('bookings.id'))
    
    booking_date = db.Column(db.Date, nullable=False)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    
    status = db.Column(db.String(20), default=CoachBookingStatus.LOCKED, nullable=False)
    
    hourly_rate = db.Column(db.Float, nullable=False)
    total_hours = db.Column(db.Float, nullable=False)
    total_amount = db.Column(db.Float, nullable=False)
    
    note = db.Column(db.Text)
    
    locked_at = db.Column(db.DateTime, default=datetime.utcnow)
    paid_at = db.Column(db.DateTime)
    cancelled_at = db.Column(db.DateTime)
    completed_at = db.Column(db.DateTime)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    review = db.relationship('CoachReview', backref='coach_booking', uselist=False, lazy=True)
    
    def is_expired(self, lock_minutes=15):
        if self.status != CoachBookingStatus.LOCKED:
            return False
        if not self.locked_at:
            return False
        return datetime.utcnow() - self.locked_at > timedelta(minutes=lock_minutes)
    
    def to_dict(self, include_details=False):
        from app.models import User, Booking
        
        result = {
            'id': self.id,
            'user_id': self.user_id,
            'coach_id': self.coach_id,
            'schedule_id': self.schedule_id,
            'court_booking_id': self.court_booking_id,
            'booking_date': self.booking_date.isoformat() if self.booking_date else None,
            'start_time': str(self.start_time),
            'end_time': str(self.end_time),
            'status': self.status,
            'hourly_rate': self.hourly_rate,
            'total_hours': self.total_hours,
            'total_amount': self.total_amount,
            'note': self.note,
            'locked_at': self.locked_at.isoformat() if self.locked_at else None,
            'paid_at': self.paid_at.isoformat() if self.paid_at else None,
            'cancelled_at': self.cancelled_at.isoformat() if self.cancelled_at else None,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }
        
        if include_details:
            coach = Coach.query.get(self.coach_id)
            if coach:
                result['coach'] = coach.to_dict()
            
            user = User.query.get(self.user_id)
            if user:
                result['user'] = {
                    'id': user.id,
                    'username': user.username
                }
            
            if self.court_booking_id:
                court_booking = Booking.query.get(self.court_booking_id)
                if court_booking:
                    result['court_booking'] = court_booking.to_dict(include_relations=True)
        
        return result

class CoachReview(db.Model):
    __tablename__ = 'coach_reviews'
    
    id = db.Column(db.Integer, primary_key=True)
    coach_id = db.Column(db.Integer, db.ForeignKey('coaches.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    coach_booking_id = db.Column(db.Integer, db.ForeignKey('coach_bookings.id'), unique=True)
    
    rating = db.Column(db.Integer, nullable=False)
    comment = db.Column(db.Text)
    
    is_anonymous = db.Column(db.Boolean, default=False)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self):
        from app.models import User
        
        result = {
            'id': self.id,
            'coach_id': self.coach_id,
            'user_id': self.user_id,
            'coach_booking_id': self.coach_booking_id,
            'rating': self.rating,
            'comment': self.comment,
            'is_anonymous': self.is_anonymous,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }
        
        if not self.is_anonymous:
            user = User.query.get(self.user_id)
            if user:
                result['user'] = {
                    'id': user.id,
                    'username': user.username
                }
        
        return result
