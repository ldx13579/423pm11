from datetime import datetime, timedelta
from flask import current_app
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger

from app import db
from app.models import Booking
from app.models.booking import BookingStatus

scheduler = BackgroundScheduler()

def init_scheduler(app):
    scheduler.init_app(app)
    
    scheduler.add_job(
        func=check_expired_bookings,
        trigger=IntervalTrigger(minutes=1),
        id='check_expired_bookings',
        name='Check and cancel expired bookings',
        replace_existing=True
    )
    
    scheduler.add_job(
        func=mark_completed_bookings,
        trigger=IntervalTrigger(hours=1),
        id='mark_completed_bookings',
        name='Mark completed bookings',
        replace_existing=True
    )
    
    scheduler.start()
    app.logger.info('Scheduler started')

def check_expired_bookings():
    with scheduler.app.app_context():
        lock_minutes = current_app.config['BOOKING_LOCK_MINUTES']
        cutoff_time = datetime.utcnow() - timedelta(minutes=lock_minutes)
        
        expired_bookings = Booking.query.filter(
            Booking.status == BookingStatus.LOCKED,
            Booking.locked_at <= cutoff_time
        ).all()
        
        for booking in expired_bookings:
            booking.status = BookingStatus.EXPIRED
            current_app.logger.info(f'Booking {booking.id} expired and cancelled')
        
        if expired_bookings:
            db.session.commit()
            current_app.logger.info(f'Cancelled {len(expired_bookings)} expired bookings')

def mark_completed_bookings():
    from app.models import TimeSlot
    from datetime import date, time
    
    with scheduler.app.app_context():
        today = date.today()
        now = datetime.utcnow().time()
        
        paid_bookings = Booking.query.filter(
            Booking.status == BookingStatus.PAID,
            Booking.booking_date <= today
        ).all()
        
        completed_count = 0
        for booking in paid_bookings:
            slot = TimeSlot.query.get(booking.slot_id)
            if not slot:
                continue
            
            if booking.booking_date < today:
                booking.status = BookingStatus.COMPLETED
                completed_count += 1
            elif booking.booking_date == today:
                if now >= slot.end_time:
                    booking.status = BookingStatus.COMPLETED
                    completed_count += 1
        
        if completed_count > 0:
            db.session.commit()
            current_app.logger.info(f'Marked {completed_count} bookings as completed')

def shutdown_scheduler():
    if scheduler.running:
        scheduler.shutdown()
