import random
import string
from datetime import datetime, date, timedelta
from flask import request, current_app
from flask_restful import Resource
from flask_jwt_extended import jwt_required, get_jwt_identity
from app import db
from app.models import User, Court, TimeSlot, Booking, SpecialDate, PriceConfig, CreditRecord, Notification
from app.models.booking import BookingStatus
from app.models.credit_record import CreditRecordType
from app.services.notification import NotificationService

def generate_entry_code(length=8):
    chars = string.ascii_uppercase + string.digits
    return ''.join(random.choices(chars, k=length))

class BookingList(Resource):
    @jwt_required()
    def get(self):
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return {'message': '用户不存在'}, 404
        
        status = request.args.get('status')
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 20, type=int)
        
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
        
        if user.credit_score < 60:
            return {'message': '信用分过低，无法预约'}, 400
        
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
        
        price = self._calculate_price(court, slot, booking_date, special_date)
        
        entry_code = generate_entry_code()
        while Booking.query.filter_by(entry_code=entry_code).first():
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
    
    def _calculate_price(self, court, slot, booking_date, special_date):
        price = court.base_price
        
        price_configs = PriceConfig.query.filter_by(
            court_type=court.court_type,
            is_active=True
        ).order_by(PriceConfig.priority.desc()).all()
        
        for config in price_configs:
            if config.day_of_week is not None and config.day_of_week != booking_date.weekday():
                continue
            if config.slot_id is not None and config.slot_id != slot.id:
                continue
            
            if config.price:
                price = config.price
            if config.price_multiplier:
                price *= config.price_multiplier
            break
        
        if special_date:
            price *= special_date.price_multiplier
        
        return round(price, 2)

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
            booking.status = BookingStatus.CANCELLED
            booking.cancelled_at = datetime.utcnow()
            db.session.commit()
            return {'message': '预约已取消'}, 200
        
        if booking.status != BookingStatus.PAID:
            return {'message': '预约状态异常，无法取消'}, 400
        
        free_cancel_hours = current_app.config['FREE_CANCEL_HOURS']
        can_cancel_free = booking.can_cancel_free(free_cancel_hours)
        
        booking.status = BookingStatus.CANCELLED
        booking.cancelled_at = datetime.utcnow()
        
        if not can_cancel_free:
            penalty = current_app.config['CREDIT_SCORE_PENALTY_LATE_CANCEL']
            score_before = user.credit_score
            score_after = max(0, score_before - penalty)
            
            user.credit_score = score_after
            
            credit_record = CreditRecord(
                user_id=user.id,
                score_change=-penalty,
                score_before=score_before,
                score_after=score_after,
                record_type=CreditRecordType.LATE_CANCEL,
                description=f'开场前{free_cancel_hours}小时内取消预约，扣除{penalty}信用分',
                reference_id=booking.id
            )
            
            db.session.add(credit_record)
        
        db.session.commit()
        
        if can_cancel_free:
            return {
                'message': '预约已免费取消',
                'booking': booking.to_dict()
            }, 200
        else:
            return {
                'message': f'预约已取消，因距开场不足{free_cancel_hours}小时，扣除{penalty}信用分',
                'booking': booking.to_dict(),
                'credit_score_before': score_before,
                'credit_score_after': score_after
            }, 200
