from datetime import datetime, timedelta
from flask import current_app
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger

from app import db
from app.models import Booking, CoachBooking
from app.models.booking import BookingStatus
from app.models.coach import CoachBookingStatus, CoachSchedule, CoachScheduleStatus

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
        func=check_expired_coach_bookings,
        trigger=IntervalTrigger(minutes=2),
        id='check_expired_coach_bookings',
        name='Check and cancel expired coach bookings',
        replace_existing=True
    )
    
    scheduler.add_job(
        func=mark_completed_bookings,
        trigger=IntervalTrigger(hours=1),
        id='mark_completed_bookings',
        name='Mark completed bookings',
        replace_existing=True
    )
    
    scheduler.add_job(
        func=mark_completed_coach_bookings,
        trigger=IntervalTrigger(hours=1),
        id='mark_completed_coach_bookings',
        name='Mark completed coach bookings',
        replace_existing=True
    )
    
    scheduler.start()
    app.logger.info('Scheduler started with all jobs')

def check_expired_bookings():
    with scheduler.app.app_context():
        lock_minutes = current_app.config['BOOKING_LOCK_MINUTES']
        cutoff_time = datetime.utcnow() - timedelta(minutes=lock_minutes)
        
        expired_bookings = Booking.query.filter(
            Booking.status == BookingStatus.LOCKED,
            Booking.locked_at <= cutoff_time
        ).with_for_update().all()
        
        for booking in expired_bookings:
            booking.status = BookingStatus.EXPIRED
            current_app.logger.info(f'Court Booking {booking.id} expired and cancelled')
        
        if expired_bookings:
            db.session.commit()
            current_app.logger.info(f'Cancelled {len(expired_bookings)} expired court bookings')

def check_expired_coach_bookings():
    with scheduler.app.app_context():
        lock_minutes = current_app.config['BOOKING_LOCK_MINUTES']
        cutoff_time = datetime.utcnow() - timedelta(minutes=lock_minutes)
        
        expired_bookings = CoachBooking.query.filter(
            CoachBooking.status == CoachBookingStatus.LOCKED,
            CoachBooking.locked_at <= cutoff_time
        ).with_for_update().all()
        
        for booking in expired_bookings:
            booking.status = CoachBookingStatus.EXPIRED
            
            if booking.schedule_id:
                schedule = CoachSchedule.query.filter_by(id=booking.schedule_id).with_for_update().first()
                if schedule and schedule.status == CoachScheduleStatus.BOOKED:
                    schedule.status = CoachScheduleStatus.AVAILABLE
                    current_app.logger.info(f'Coach Schedule {schedule.id} released from booking {booking.id}')
            
            current_app.logger.info(f'Coach Booking {booking.id} expired and cancelled')
        
        if expired_bookings:
            db.session.commit()
            current_app.logger.info(f'Cancelled {len(expired_bookings)} expired coach bookings')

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
            current_app.logger.info(f'Marked {completed_count} court bookings as completed')

def mark_completed_coach_bookings():
    from datetime import date, time
    
    with scheduler.app.app_context():
        today = date.today()
        now = datetime.utcnow().time()
        
        paid_bookings = CoachBooking.query.filter(
            CoachBooking.status == CoachBookingStatus.PAID,
            CoachBooking.booking_date <= today
        ).all()
        
        completed_count = 0
        for booking in paid_bookings:
            if booking.booking_date < today:
                booking.status = CoachBookingStatus.COMPLETED
                
                if booking.schedule_id:
                    schedule = CoachSchedule.query.filter_by(id=booking.schedule_id).with_for_update().first()
                    if schedule and schedule.status == CoachScheduleStatus.BOOKED:
                        schedule.status = CoachScheduleStatus.AVAILABLE
                
                completed_count += 1
            elif booking.booking_date == today:
                if now >= booking.end_time:
                    booking.status = CoachBookingStatus.COMPLETED
                    
                    if booking.schedule_id:
                        schedule = CoachSchedule.query.filter_by(id=booking.schedule_id).with_for_update().first()
                        if schedule and schedule.status == CoachScheduleStatus.BOOKED:
                            schedule.status = CoachScheduleStatus.AVAILABLE
                    
                    completed_count += 1
        
        if completed_count > 0:
            db.session.commit()
            current_app.logger.info(f'Marked {completed_count} coach bookings as completed')

def shutdown_scheduler():
    if scheduler.running:
        scheduler.shutdown()
