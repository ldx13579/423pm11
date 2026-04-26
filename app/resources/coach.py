from datetime import datetime, date, time, timedelta
from flask import request, current_app
from flask_restful import Resource
from flask_jwt_extended import jwt_required, get_jwt_identity
from sqlalchemy.orm import joinedload
from app import db
from app.models import (
    User, Booking, BookingStatus,
    Coach, CoachStatus, CoachSpecialty,
    CoachSchedule, CoachScheduleStatus,
    CoachBooking, CoachBookingStatus,
    CoachReview
)

class CoachList(Resource):
    def get(self):
        specialty = request.args.get('specialty')
        status = request.args.get('status', CoachStatus.ACTIVE)
        rating_min = request.args.get('rating_min', type=float)
        
        query = Coach.query
        
        if specialty:
            query = query.filter_by(specialty=specialty)
        
        if status:
            query = query.filter_by(status=status)
        
        if rating_min:
            query = query.filter(Coach.rating >= rating_min)
        
        query = query.order_by(Coach.rating.desc(), Coach.review_count.desc())
        
        coaches = query.all()
        
        return {
            'coaches': [c.to_dict() for c in coaches],
            'total': len(coaches)
        }, 200
    
    @jwt_required()
    def post(self):
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user or not user.is_admin:
            return {'message': '权限不足'}, 403
        
        data = request.get_json()
        
        required_fields = ['name', 'phone', 'specialty', 'hourly_rate']
        for field in required_fields:
            if field not in data:
                return {'message': f'{field} 不能为空'}, 400
        
        if data.get('user_id'):
            existing = Coach.query.filter_by(user_id=data['user_id']).first()
            if existing:
                return {'message': '该用户已绑定教练'}, 400
        
        coach = Coach(
            user_id=data.get('user_id'),
            name=data['name'],
            phone=data['phone'],
            avatar=data.get('avatar'),
            specialty=data['specialty'],
            description=data.get('description'),
            experience_years=data.get('experience_years', 0),
            certifications=data.get('certifications'),
            achievements=data.get('achievements'),
            hourly_rate=data['hourly_rate'],
            status=data.get('status', CoachStatus.ACTIVE)
        )
        
        db.session.add(coach)
        db.session.commit()
        
        return {'message': '教练创建成功', 'coach': coach.to_dict(include_details=True)}, 201

class CoachDetail(Resource):
    def get(self, coach_id):
        coach = Coach.query.filter_by(id=coach_id).first()
        
        if not coach:
            return {'message': '教练不存在'}, 404
        
        return {'coach': coach.to_dict(include_details=True)}, 200
    
    @jwt_required()
    def put(self, coach_id):
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return {'message': '用户不存在'}, 404
        
        coach = Coach.query.filter_by(id=coach_id).first()
        
        if not coach:
            return {'message': '教练不存在'}, 404
        
        if not user.is_admin and coach.user_id != user_id:
            return {'message': '权限不足'}, 403
        
        data = request.get_json()
        
        if data.get('name'):
            coach.name = data['name']
        if data.get('phone'):
            coach.phone = data['phone']
        if 'avatar' in data:
            coach.avatar = data['avatar']
        if data.get('specialty'):
            coach.specialty = data['specialty']
        if 'description' in data:
            coach.description = data['description']
        if data.get('experience_years') is not None:
            coach.experience_years = data['experience_years']
        if 'certifications' in data:
            coach.certifications = data['certifications']
        if 'achievements' in data:
            coach.achievements = data['achievements']
        if data.get('hourly_rate'):
            coach.hourly_rate = data['hourly_rate']
        if data.get('status'):
            coach.status = data['status']
        
        db.session.commit()
        
        return {'message': '教练信息更新成功', 'coach': coach.to_dict(include_details=True)}, 200

class CoachScheduleList(Resource):
    def get(self, coach_id):
        coach = Coach.query.filter_by(id=coach_id).first()
        
        if not coach:
            return {'message': '教练不存在'}, 404
        
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        status = request.args.get('status')
        include_recurring = request.args.get('include_recurring', 'true').lower() == 'true'
        
        query = CoachSchedule.query.filter_by(coach_id=coach_id)
        
        if start_date:
            try:
                start = datetime.strptime(start_date, '%Y-%m-%d').date()
                query = query.filter(
                    db.or_(
                        CoachSchedule.schedule_date >= start,
                        CoachSchedule.is_recurring == True)
                )
            except ValueError:
                pass
        
        if end_date:
            try:
                end = datetime.strptime(end_date, '%Y-%m-%d').date()
                query = query.filter(
                    db.or_(
                        CoachSchedule.schedule_date <= end,
                        CoachSchedule.is_recurring == True)
                )
            except ValueError:
                pass
        
        if status:
            query = query.filter_by(status=status)
        
        if not include_recurring:
            query = query.filter_by(is_recurring=False)
        
        query = query.order_by(CoachSchedule.schedule_date, CoachSchedule.start_time)
        
        schedules = query.all()
        
        return {
            'coach_id': coach_id,
            'schedules': [s.to_dict() for s in schedules],
            'total': len(schedules)
        }, 200
    
    @jwt_required()
    def post(self, coach_id):
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return {'message': '用户不存在'}, 404
        
        coach = Coach.query.filter_by(id=coach_id).first()
        
        if not coach:
            return {'message': '教练不存在'}, 404
        
        if not user.is_admin and coach.user_id != user_id:
            return {'message': '权限不足'}, 403
        
        data = request.get_json()
        
        required_fields = ['start_time', 'end_time']
        for field in required_fields:
            if field not in data:
                return {'message': f'{field} 不能为空'}, 400
        
        is_recurring = data.get('is_recurring', False)
        
        if not is_recurring and 'schedule_date' not in data:
            return {'message': '非重复排期必须指定日期'}, 400
        
        if is_recurring and 'day_of_week' not in data:
            return {'message': '重复排期必须指定星期几'}, 400
        
        try:
            start_time = datetime.strptime(data['start_time'], '%H:%M:%S').time()
            end_time = datetime.strptime(data['end_time'], '%H:%M:%S').time()
        except ValueError:
            return {'message': '时间格式错误，应为 HH:MM:SS'}, 400
        
        schedule_date = None
        if data.get('schedule_date'):
            try:
                schedule_date = datetime.strptime(data['schedule_date'], '%Y-%m-%d').date()
            except ValueError:
                return {'message': '日期格式错误，应为 YYYY-MM-DD'}, 400
        
        schedule = CoachSchedule(
            coach_id=coach_id,
            day_of_week=data.get('day_of_week'),
            schedule_date=schedule_date,
            start_time=start_time,
            end_time=end_time,
            status=data.get('status', CoachScheduleStatus.AVAILABLE),
            custom_rate=data.get('custom_rate'),
            is_recurring=is_recurring,
            recurring_weeks=data.get('recurring_weeks', 1),
            note=data.get('note')
        )
        
        db.session.add(schedule)
        db.session.commit()
        
        return {'message': '排期创建成功', 'schedule': schedule.to_dict()}, 201

class CoachScheduleDetail(Resource):
    @jwt_required()
    def put(self, coach_id, schedule_id):
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return {'message': '用户不存在'}, 404
        
        coach = Coach.query.filter_by(id=coach_id).first()
        
        if not coach:
            return {'message': '教练不存在'}, 404
        
        if not user.is_admin and coach.user_id != user_id:
            return {'message': '权限不足'}, 403
        
        schedule = CoachSchedule.query.filter_by(id=schedule_id, coach_id=coach_id).first()
        
        if not schedule:
            return {'message': '排期不存在'}, 404
        
        data = request.get_json()
        
        if data.get('status'):
            schedule.status = data['status']
        if data.get('custom_rate') is not None:
            schedule.custom_rate = data['custom_rate']
        if 'note' in data:
            schedule.note = data['note']
        if data.get('start_time'):
            try:
                schedule.start_time = datetime.strptime(data['start_time'], '%H:%M:%S').time()
            except ValueError:
                pass
        if data.get('end_time'):
            try:
                schedule.end_time = datetime.strptime(data['end_time'], '%H:%M:%S').time()
            except ValueError:
                pass
        
        db.session.commit()
        
        return {'message': '排期更新成功', 'schedule': schedule.to_dict()}, 200
    
    @jwt_required()
    def delete(self, coach_id, schedule_id):
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return {'message': '用户不存在'}, 404
        
        coach = Coach.query.filter_by(id=coach_id).first()
        
        if not coach:
            return {'message': '教练不存在'}, 404
        
        if not user.is_admin and coach.user_id != user_id:
            return {'message': '权限不足'}, 403
        
        schedule = CoachSchedule.query.filter_by(id=schedule_id, coach_id=coach_id).first()
        
        if not schedule:
            return {'message': '排期不存在'}, 404
        
        if schedule.status == CoachScheduleStatus.BOOKED:
            return {'message': '已预约的排期不能删除'}, 400
        
        db.session.delete(schedule)
        db.session.commit()
        
        return {'message': '排期已删除'}, 200

class CoachBookingList(Resource):
    @jwt_required()
    def get(self):
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return {'message': '用户不存在'}, 404
        
        status = request.args.get('status')
        coach_id = request.args.get('coach_id', type=int)
        page = max(1, request.args.get('page', 1, type=int))
        max_page_size = current_app.config.get('MAX_PAGE_SIZE', 100)
        default_page_size = current_app.config.get('DEFAULT_PAGE_SIZE', 20)
        per_page = request.args.get('per_page', default_page_size, type=int)
        per_page = max(1, min(per_page, max_page_size))
        
        query = CoachBooking.query.options(
            joinedload(CoachBooking.coach)
        )
        
        is_coach = Coach.query.filter_by(user_id=user_id).first()
        if is_coach and user.is_admin:
            all_bookings = request.args.get('all', 'false').lower() == 'true'
            if all_bookings:
                pass
            else:
                query = query.filter(
                    db.or_(CoachBooking.user_id == user_id, CoachBooking.coach_id == is_coach.id)
                )
        elif is_coach:
            query = query.filter(CoachBooking.coach_id == is_coach.id)
        else:
            query = query.filter_by(user_id=user_id)
        
        if status:
            query = query.filter_by(status=status)
        
        if coach_id:
            query = query.filter_by(coach_id=coach_id)
        
        query = query.order_by(CoachBooking.created_at.desc())
        pagination = query.paginate(page=page, per_page=per_page, error_out=False)
        
        return {
            'bookings': [b.to_dict(include_details=True) for b in pagination.items],
            'total': pagination.total,
            'page': page,
            'per_page': per_page,
            'pages': pagination.pages
        }, 200
    
    @jwt_required()
    def post(self):
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return {'message': '用户不存在'}, 404
        
        data = request.get_json()
        
        required_fields = ['coach_id', 'booking_date', 'start_time', 'end_time']
        for field in required_fields:
            if field not in data:
                return {'message': f'{field} 不能为空'}, 400
        
        coach = Coach.query.filter_by(id=data['coach_id']).first()
        
        if not coach or coach.status != CoachStatus.ACTIVE:
            return {'message': '教练不存在或不可用'}, 404
        
        try:
            booking_date = datetime.strptime(data['booking_date'], '%Y-%m-%d').date()
            start_time = datetime.strptime(data['start_time'], '%H:%M:%S').time()
            end_time = datetime.strptime(data['end_time'], '%H:%M:%S').time()
        except ValueError:
            return {'message': '日期或时间格式错误'}, 400
        
        if booking_date < date.today():
            return {'message': '不能预约过去的日期'}, 400
        
        start_dt = datetime.combine(booking_date, start_time)
        end_dt = datetime.combine(booking_date, end_time)
        total_hours = (end_dt - start_dt).total_seconds() / 3600
        
        if total_hours <= 0:
            return {'message': '结束时间必须晚于开始时间'}, 400
        
        schedule_id = data.get('schedule_id')
        if schedule_id:
            schedule = CoachSchedule.query.filter_by(id=schedule_id, coach_id=coach.id).first()
            if schedule:
                hourly_rate = schedule.get_effective_rate()
            else:
                hourly_rate = coach.hourly_rate
        else:
            hourly_rate = coach.hourly_rate
        
        total_amount = hourly_rate * total_hours
        total_amount = round(total_amount, 2)
        
        existing_booking = CoachBooking.query.filter(
            CoachBooking.coach_id == coach.id,
            CoachBooking.booking_date == booking_date,
            CoachBooking.status.in_([CoachBookingStatus.LOCKED, CoachBookingStatus.CONFIRMED, CoachBookingStatus.PAID]),
            db.or_(
                db.and_(CoachBooking.start_time <= start_time, CoachBooking.end_time > start_time),
                db.and_(CoachBooking.start_time < end_time, CoachBooking.end_time >= end_time),
                db.and_(CoachBooking.start_time >= start_time, CoachBooking.end_time <= end_time)
            )
        ).first()
        
        if existing_booking:
            return {'message': '该时段已被预约'}, 400
        
        booking = CoachBooking(
            user_id=user_id,
            coach_id=coach.id,
            schedule_id=schedule_id,
            court_booking_id=data.get('court_booking_id'),
            booking_date=booking_date,
            start_time=start_time,
            end_time=end_time,
            status=CoachBookingStatus.LOCKED,
            hourly_rate=hourly_rate,
            total_hours=total_hours,
            total_amount=total_amount,
            note=data.get('note')
        )
        
        db.session.add(booking)
        db.session.commit()
        
        return {
            'message': '教练预约锁定成功，请在15分钟内完成支付',
            'booking': booking.to_dict(include_details=True),
            'lock_minutes': current_app.config['BOOKING_LOCK_MINUTES']
        }, 201

class CoachBookingDetail(Resource):
    @jwt_required()
    def get(self, booking_id):
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return {'message': '用户不存在'}, 404
        
        booking = CoachBooking.query.options(
            joinedload(CoachBooking.coach)
        ).filter_by(id=booking_id).first()
        
        if not booking:
            return {'message': '预约不存在'}, 404
        
        is_coach = Coach.query.filter_by(user_id=user_id).first()
        is_allowed = (
            booking.user_id == user_id or
            (is_coach and booking.coach_id == is_coach.id) or
            user.is_admin
        )
        
        if not is_allowed:
            return {'message': '权限不足'}, 403
        
        return {'booking': booking.to_dict(include_details=True)}, 200

class CoachBookingPayment(Resource):
    @jwt_required()
    def post(self, booking_id):
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return {'message': '用户不存在'}, 404
        
        try:
            db.session.begin_nested()
            
            booking = CoachBooking.query.filter_by(id=booking_id).with_for_update().first()
            
            if not booking:
                db.session.rollback()
                return {'message': '预约不存在'}, 404
            
            if booking.user_id != user_id:
                db.session.rollback()
                return {'message': '权限不足'}, 403
            
            if booking.status == CoachBookingStatus.PAID:
                db.session.rollback()
                return {'message': '预约已支付'}, 400
            
            if booking.status in [CoachBookingStatus.CANCELLED, CoachBookingStatus.EXPIRED, CoachBookingStatus.COMPLETED]:
                db.session.rollback()
                return {'message': '预约已失效，无法支付'}, 400
            
            if booking.is_expired(current_app.config['BOOKING_LOCK_MINUTES']):
                booking.status = CoachBookingStatus.EXPIRED
                db.session.commit()
                return {'message': '预约锁定已超时，请重新预约'}, 400
            
            booking.status = CoachBookingStatus.PAID
            booking.paid_at = datetime.utcnow()
            
            if booking.schedule_id:
                schedule = CoachSchedule.query.filter_by(id=booking.schedule_id).with_for_update().first()
                if schedule and schedule.status == CoachScheduleStatus.AVAILABLE:
                    schedule.status = CoachScheduleStatus.BOOKED
            
            db.session.commit()
            
            return {
                'message': '支付成功，教练预约已确认',
                'booking': booking.to_dict(include_details=True)
            }, 200
            
        except Exception as e:
            db.session.rollback()
            return {'message': f'支付失败: {str(e)}'}, 500

class CoachBookingCancel(Resource):
    @jwt_required()
    def post(self, booking_id):
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return {'message': '用户不存在'}, 404
        
        try:
            db.session.begin_nested()
            
            booking = CoachBooking.query.filter_by(id=booking_id).with_for_update().first()
            
            if not booking:
                db.session.rollback()
                return {'message': '预约不存在'}, 404
            
            is_coach = Coach.query.filter_by(user_id=user_id).first()
            is_allowed = (
                booking.user_id == user_id or
                (is_coach and booking.coach_id == is_coach.id) or
                user.is_admin
            )
            
            if not is_allowed:
                db.session.rollback()
                return {'message': '权限不足'}, 403
            
            if booking.status in [CoachBookingStatus.CANCELLED, CoachBookingStatus.EXPIRED, CoachBookingStatus.COMPLETED]:
                db.session.rollback()
                return {'message': '预约已取消或失效'}, 400
            
            if booking.status == CoachBookingStatus.LOCKED:
                booking.status = CoachBookingStatus.CANCELLED
                booking.cancelled_at = datetime.utcnow()
                
                if booking.schedule_id:
                    schedule = CoachSchedule.query.filter_by(id=booking.schedule_id).with_for_update().first()
                    if schedule and schedule.status == CoachScheduleStatus.BOOKED:
                        schedule.status = CoachScheduleStatus.AVAILABLE
                
                db.session.commit()
                return {'message': '预约已取消'}, 200
            
            if booking.status != CoachBookingStatus.PAID:
                db.session.rollback()
                return {'message': '预约状态异常，无法取消'}, 400
            
            booking_datetime = datetime.combine(booking.booking_date, booking.start_time)
            free_cancel_hours = current_app.config['FREE_CANCEL_HOURS']
            
            can_cancel_free = datetime.utcnow() + timedelta(hours=free_cancel_hours) <= booking_datetime
            
            booking.status = CoachBookingStatus.CANCELLED
            booking.cancelled_at = datetime.utcnow()
            
            if booking.schedule_id:
                schedule = CoachSchedule.query.filter_by(id=booking.schedule_id).with_for_update().first()
                if schedule and schedule.status == CoachScheduleStatus.BOOKED:
                    schedule.status = CoachScheduleStatus.AVAILABLE
            
            db.session.commit()
            
            if can_cancel_free:
                return {
                    'message': '预约已免费取消',
                    'booking': booking.to_dict()
                }, 200
            else:
                return {
                    'message': f'预约已取消，因距开始不足{free_cancel_hours}小时，可能需按规则退款',
                    'booking': booking.to_dict()
                }, 200
                
        except Exception as e:
            db.session.rollback()
            return {'message': f'取消失败: {str(e)}'}, 500

class CoachReviewList(Resource):
    def get(self, coach_id):
        coach = Coach.query.filter_by(id=coach_id).first()
        
        if not coach:
            return {'message': '教练不存在'}, 404
        
        page = max(1, request.args.get('page', 1, type=int))
        max_page_size = current_app.config.get('MAX_PAGE_SIZE', 100)
        default_page_size = current_app.config.get('DEFAULT_PAGE_SIZE', 20)
        per_page = request.args.get('per_page', default_page_size, type=int)
        per_page = max(1, min(per_page, max_page_size))
        
        query = CoachReview.query.filter_by(coach_id=coach_id).order_by(CoachReview.created_at.desc())
        pagination = query.paginate(page=page, per_page=per_page, error_out=False)
        
        return {
            'coach_id': coach_id,
            'reviews': [r.to_dict() for r in pagination.items],
            'total': pagination.total,
            'page': page,
            'per_page': per_page,
            'pages': pagination.pages
        }, 200
    
    @jwt_required()
    def post(self, coach_id):
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return {'message': '用户不存在'}, 404
        
        data = request.get_json()
        
        required_fields = ['coach_booking_id', 'rating']
        for field in required_fields:
            if field not in data:
                return {'message': f'{field} 不能为空'}, 400
        
        try:
            db.session.begin_nested()
            
            coach = Coach.query.filter_by(id=coach_id).with_for_update().first()
            
            if not coach:
                db.session.rollback()
                return {'message': '教练不存在'}, 404
            
            booking = CoachBooking.query.filter_by(
                id=data['coach_booking_id'],
                user_id=user_id,
                coach_id=coach_id,
                status=CoachBookingStatus.COMPLETED
            ).with_for_update().first()
            
            if not booking:
                db.session.rollback()
                return {'message': '只能评价已完成的预约'}, 400
            
            existing_review = CoachReview.query.filter_by(coach_booking_id=booking.id).first()
            if existing_review:
                db.session.rollback()
                return {'message': '已评价过该预约'}, 400
            
            rating = data['rating']
            if rating < 1 or rating > 5:
                db.session.rollback()
                return {'message': '评分需在1-5之间'}, 400
            
            review = CoachReview(
                coach_id=coach_id,
                user_id=user_id,
                coach_booking_id=booking.id,
                rating=rating,
                comment=data.get('comment'),
                is_anonymous=data.get('is_anonymous', False)
            )
            
            db.session.add(review)
            db.session.flush()
            
            stats = coach.refresh_rating()
            
            db.session.commit()
            
            return {
                'message': '评价成功',
                'review': review.to_dict(),
                'coach_stats': stats
            }, 201
            
        except Exception as e:
            db.session.rollback()
            return {'message': f'评价失败: {str(e)}'}, 500
