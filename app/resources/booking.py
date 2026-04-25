import random
import string
import hashlib
from datetime import datetime, date, timedelta
from flask import request, current_app
from flask_restful import Resource
from flask_jwt_extended import jwt_required, get_jwt_identity
from app import db
from app.models import User, Court, TimeSlot, Booking, SpecialDate, PriceConfig, CreditRecord, Notification
from app.models.booking import BookingStatus
from app.models.credit_record import CreditRecordType
from app.services.notification import NotificationService
from app.services.price_calculator import calculate_price

def generate_entry_code(length=8, max_retries=None):
    if max_retries is None:
        max_retries = current_app.config.get('MAX_ENTRY_CODE_RETRIES', 10)
    
    chars = string.ascii_uppercase + string.digits
    
    for _ in range(max_retries):
        code = ''.join(random.choices(chars, k=length))
        if not Booking.query.filter_by(entry_code=code).first():
            return code
    
    timestamp = datetime.utcnow().strftime('%Y%m%d%H%M%S%f')
    hash_obj = hashlib.md5(timestamp.encode())
    hash_hex = hash_obj.hexdigest().upper()
    code = hash_hex[:length]
    retry_count = 0
    max_hash_retries = 100
    
    while Booking.query.filter_by(entry_code=code).first() and retry_count < max_hash_retries:
        timestamp = datetime.utcnow().strftime('%Y%m%d%H%M%S%f') + str(random.randint(0, 9999))
        hash_obj = hashlib.md5(timestamp.encode())
        hash_hex = hash_obj.hexdigest().upper()
        code = hash_hex[:length]
        retry_count += 1
    
    if retry_count >= max_hash_retries:
        code = _generate_unique_code_by_timestamp(length)
    
    return code

def _generate_unique_code_by_timestamp(length):
    chars = string.ascii_uppercase + string.digits
    timestamp = int(datetime.utcnow().timestamp() * 1000000)
    
    code_parts = []
    for i in range(length):
        code_parts.append(chars[timestamp % len(chars)])
        timestamp = timestamp // len(chars)
    
    code = ''.join(code_parts)
    suffix = 0
    while Booking.query.filter_by(entry_code=code).first():
        suffix += 1
        code = ''.join(code_parts[:-1]) + chars[suffix % len(chars)]
    
    return code

def _get_user_lock_cancel_count(user_id, hours=1):
    cutoff_time = datetime.utcnow() - timedelta(hours=hours)
    count = Booking.query.filter(
        Booking.user_id == user_id,
        Booking.status == BookingStatus.CANCELLED,
        Booking.locked_at >= cutoff_time,
        Booking.paid_at == None
    ).count()
    return count

class BookingList(Resource):
    @jwt_required()
    def get(self):
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return {'message': '用户不存在'}, 404
        
        status = request.args.get('status')
        page = max(1, request.args.get('page', 1, type=int))
        
        max_page_size = current_app.config.get('MAX_PAGE_SIZE', 100)
        default_page_size = current_app.config.get('DEFAULT_PAGE_SIZE', 20)
        per_page = request.args.get('per_page', default_page_size, type=int)
        per_page = max(1, min(per_page, max_page_size))
        
        query = Booking.query.filter_by(user_id=user_id)
        
        if user.is_admin:
            all_user = request.args.get('all', 'false').lower() == 'true'
            if all_user:
                query = Booking.query
        
        if status:
            query = query.filter_by(status=status)
        
        query = query.order_by(Booking.created_at.desc())
        
        pagination = query.paginate(page=page, per_page=per_page, error_out=False)
        
        bookings = []
        for booking in pagination.items:
            booking_dict = booking.to_dict()
            court = Court.query.get(booking.court_id)
            slot = TimeSlot.query.get(booking.slot_id)
            if court:
                booking_dict['court'] = court.to_dict()
            if slot:
                booking_dict['slot'] = slot.to_dict()
            bookings.append(booking_dict)
        
        return {
            'bookings': bookings,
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
        
        min_credit_score = 60
        if user.credit_score < min_credit_score:
            return {
                'message': f'信用分过低，无法预约。当前信用分：{user.credit_score}，最低要求：{min_credit_score}'
            }, 400
        
        data = request.get_json()
        
        if not data or not data.get('court_id') or not data.get('slot_id') or not data.get('booking_date'):
            return {'message': '场地、时段和日期不能为空'}, 400
        
        try:
            booking_date = datetime.strptime(data['booking_date'], '%Y-%m-%d').date()
        except ValueError:
            return {'message': '日期格式错误，应为YYYY-MM-DD'}, 400
        
        if booking_date < date.today():
            return {'message': '不能预约过去的日期'}, 400
        
        court = Court.query.get(data['court_id'])
        if not court or not court.is_active:
            return {'message': '场地不存在或已停用'}, 404
        
        slot = TimeSlot.query.get(data['slot_id'])
        if not slot or not slot.is_active:
            return {'message': '时段不存在或已停用'}, 404
        
        if slot.day_of_week != booking_date.weekday():
            return {'message': '时段与日期不匹配'}, 400
        
        special_date = SpecialDate.query.filter_by(date=booking_date).first()
        if special_date and not special_date.is_bookable:
            return {'message': f'{special_date.name}不可预约'}, 400
        
        existing_booking = Booking.query.filter(
            Booking.court_id == court.id,
            Booking.slot_id == slot.id,
            Booking.booking_date == booking_date,
            Booking.status.in_([BookingStatus.LOCKED, BookingStatus.PAID])
        ).first()
        
        if existing_booking:
            if existing_booking.status == BookingStatus.LOCKED:
                if existing_booking.is_expired(current_app.config['BOOKING_LOCK_MINUTES']):
                    existing_booking.status = BookingStatus.EXPIRED
                    db.session.commit()
                else:
                    return {'message': '该时段已被锁定，请稍后再试'}, 400
            else:
                return {'message': '该时段已被预约'}, 400
        
        price = calculate_price(court, slot, booking_date, special_date)
        
        entry_code = generate_entry_code()
        
        booking = Booking(
            user_id=user_id,
            court_id=court.id,
            slot_id=slot.id,
            booking_date=booking_date,
            status=BookingStatus.LOCKED,
            price=price,
            entry_code=entry_code,
            locked_at=datetime.utcnow()
        )
        
        db.session.add(booking)
        db.session.commit()
        
        return {
            'message': '预约锁定成功，请在15分钟内完成支付',
            'booking': booking.to_dict(),
            'lock_minutes': current_app.config['BOOKING_LOCK_MINUTES']
        }, 201

class BookingDetail(Resource):
    @jwt_required()
    def get(self, booking_id):
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return {'message': '用户不存在'}, 404
        
        booking = Booking.query.get(booking_id)
        
        if not booking:
            return {'message': '预约不存在'}, 404
        
        if not user.is_admin and booking.user_id != user_id:
            return {'message': '权限不足'}, 403
        
        booking_dict = booking.to_dict()
        court = Court.query.get(booking.court_id)
        slot = TimeSlot.query.get(booking.slot_id)
        if court:
            booking_dict['court'] = court.to_dict()
        if slot:
            booking_dict['slot'] = slot.to_dict()
        
        return {'booking': booking_dict}, 200

class BookingPayment(Resource):
    @jwt_required()
    def post(self, booking_id):
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return {'message': '用户不存在'}, 404
        
        booking = Booking.query.get(booking_id)
        
        if not booking:
            return {'message': '预约不存在'}, 404
        
        if booking.user_id != user_id:
            return {'message': '权限不足'}, 403
        
        if booking.status == BookingStatus.PAID:
            return {'message': '预约已支付'}, 400
        
        if booking.status in [BookingStatus.CANCELLED, BookingStatus.EXPIRED, BookingStatus.COMPLETED]:
            return {'message': '预约已失效，无法支付'}, 400
        
        if booking.is_expired(current_app.config['BOOKING_LOCK_MINUTES']):
            booking.status = BookingStatus.EXPIRED
            db.session.commit()
            return {'message': '预约锁定已超时，请重新预约'}, 400
        
        booking.status = BookingStatus.PAID
        booking.paid_at = datetime.utcnow()
        
        db.session.commit()
        
        notification_service = NotificationService(current_app)
        notification_service.send_booking_confirmation(booking)
        
        return {
            'message': '支付成功，预约已确认',
            'booking': booking.to_dict()
        }, 200

class BookingCancel(Resource):
    @jwt_required()
    def post(self, booking_id):
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return {'message': '用户不存在'}, 404
        
        booking = Booking.query.get(booking_id)
        
        if not booking:
            return {'message': '预约不存在'}, 404
        
        if booking.user_id != user_id and not user.is_admin:
            return {'message': '权限不足'}, 403
        
        if booking.status in [BookingStatus.CANCELLED, BookingStatus.EXPIRED, BookingStatus.COMPLETED]:
            return {'message': '预约已取消或失效'}, 400
        
        if booking.status == BookingStatus.LOCKED:
            max_lock_cancels = current_app.config.get('MAX_LOCK_CANCELS_PER_HOUR', 3)
            lock_abuse_penalty = current_app.config.get('CREDIT_SCORE_PENALTY_LOCK_ABUSE', 2)
            min_credit_score = current_app.config.get('CREDIT_SCORE_MINIMUM', 0)
            
            recent_cancels = _get_user_lock_cancel_count(user_id, hours=1)
            
            booking.status = BookingStatus.CANCELLED
            booking.cancelled_at = datetime.utcnow()
            
            if recent_cancels >= max_lock_cancels:
                score_before = user.credit_score
                actual_penalty = min(lock_abuse_penalty, score_before - min_credit_score)
                
                if actual_penalty > 0:
                    score_after = score_before - actual_penalty
                    user.credit_score = score_after
                    
                    credit_record = CreditRecord(
                        user_id=user.id,
                        score_change=-actual_penalty,
                        score_before=score_before,
                        score_after=score_after,
                        record_type=CreditRecordType.LOCK_ABUSE,
                        description=f'1小时内第{recent_cancels + 1}次锁定后取消预约，扣除{actual_penalty}信用分',
                        reference_id=booking.id
                    )
                    
                    db.session.add(credit_record)
                    
                    db.session.commit()
                    
                    return {
                        'message': f'预约已取消。因1小时内频繁锁定取消({recent_cancels + 1}次)，扣除{actual_penalty}信用分',
                        'booking': booking.to_dict(),
                        'credit_score_before': score_before,
                        'credit_score_after': score_after
                    }, 200
            
            db.session.commit()
            
            return {
                'message': '预约已取消',
                'recent_lock_cancels': recent_cancels + 1,
                'max_allowed': max_lock_cancels
            }, 200
        
        if booking.status != BookingStatus.PAID:
            return {'message': '预约状态异常，无法取消'}, 400
        
        free_cancel_hours = current_app.config['FREE_CANCEL_HOURS']
        can_cancel_free = booking.can_cancel_free(free_cancel_hours)
        
        booking.status = BookingStatus.CANCELLED
        booking.cancelled_at = datetime.utcnow()
        
        if not can_cancel_free:
            penalty = current_app.config['CREDIT_SCORE_PENALTY_LATE_CANCEL']
            min_credit_score = current_app.config.get('CREDIT_SCORE_MINIMUM', 0)
            score_before = user.credit_score
            actual_penalty = min(penalty, score_before - min_credit_score)
            score_after = score_before - actual_penalty
            
            user.credit_score = score_after
            
            credit_record = CreditRecord(
                user_id=user.id,
                score_change=-actual_penalty,
                score_before=score_before,
                score_after=score_after,
                record_type=CreditRecordType.LATE_CANCEL,
                description=f'开场前{free_cancel_hours}小时内取消预约，扣除{actual_penalty}信用分',
                reference_id=booking.id
            )
            
            db.session.add(credit_record)
            
            db.session.commit()
            
            return {
                'message': f'预约已取消，因距开场不足{free_cancel_hours}小时，扣除{actual_penalty}信用分',
                'booking': booking.to_dict(),
                'credit_score_before': score_before,
                'credit_score_after': score_after
            }, 200
        
        db.session.commit()
        
        return {
            'message': '预约已免费取消',
            'booking': booking.to_dict()
        }, 200
