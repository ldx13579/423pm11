from datetime import datetime, date, timedelta
from flask import request
from flask_restful import Resource
from app import db
from app.models import Court, TimeSlot, Booking, SpecialDate, PriceConfig
from app.models.booking import BookingStatus

class AvailableSlots(Resource):
    def get(self):
        date_str = request.args.get('date')
        court_type = request.args.get('court_type')
        court_id = request.args.get('court_id', type=int)
        
        if not date_str:
            return {'message': '日期不能为空'}, 400
        
        try:
            query_date = datetime.strptime(date_str, '%Y-%m-%d').date()
        except ValueError:
            return {'message': '日期格式错误，应为YYYY-MM-DD'}, 400
        
        if query_date < date.today():
            return {'message': '不能查询过去的日期'}, 400
        
        special_date = SpecialDate.query.filter_by(date=query_date).first()
        
        if special_date and not special_date.is_bookable:
            return {
                'message': f'{special_date.name}不可预约',
                'date': date_str,
                'is_bookable': False,
                'slots': []
            }, 200
        
        day_of_week = query_date.weekday()
        
        query = Court.query.filter_by(is_active=True)
        
        if court_type:
            query = query.filter_by(court_type=court_type)
        
        if court_id:
            query = query.filter_by(id=court_id)
        
        courts = query.all()
        
        slots = TimeSlot.query.filter_by(
            day_of_week=day_of_week,
            is_active=True
        ).all()
        
        if not slots:
            default_slots = self._get_default_slots(day_of_week)
            return {
                'message': '当日暂无可用时段配置',
                'date': date_str,
                'is_bookable': True,
                'courts': [court.to_dict() for court in courts],
                'slots': default_slots
            }, 200
        
        result = []
        
        for court in courts:
            court_slots = []
            
            for slot in slots:
                price = self._calculate_price(court, slot, query_date, special_date)
                
                existing_booking = Booking.query.filter(
                    Booking.court_id == court.id,
                    Booking.slot_id == slot.id,
                    Booking.booking_date == query_date,
                    Booking.status.in_([BookingStatus.LOCKED, BookingStatus.PAID])
                ).first()
                
                is_available = existing_booking is None
                
                if existing_booking and existing_booking.status == BookingStatus.LOCKED:
                    if existing_booking.is_expired():
                        is_available = True
                
                court_slots.append({
                    'slot': slot.to_dict(),
                    'price': price,
                    'is_available': is_available,
                    'booking_id': existing_booking.id if existing_booking and is_available == False else None
                })
            
            result.append({
                'court': court.to_dict(),
                'slots': court_slots
            })
        
        return {
            'date': date_str,
            'is_bookable': True,
            'special_date': special_date.to_dict() if special_date else None,
            'courts_with_slots': result,
            'total_courts': len(courts),
            'total_slots': len(slots)
        }, 200
    
    def _get_default_slots(self, day_of_week):
        default_times = [
            ('早场', '08:00:00', '10:00:00'),
            ('上午场', '10:00:00', '12:00:00'),
            ('下午场', '14:00:00', '16:00:00'),
            ('晚场', '18:00:00', '20:00:00'),
            ('夜场', '20:00:00', '22:00:00'),
        ]
        
        return [
            {
                'slot_name': name,
                'start_time': start,
                'end_time': end,
                'day_of_week': day_of_week,
                'is_active': True
            }
            for name, start, end in default_times
        ]
    
    def _calculate_price(self, court, slot, query_date, special_date):
        price = court.base_price
        
        price_configs = PriceConfig.query.filter_by(
            court_type=court.court_type,
            is_active=True
        ).order_by(PriceConfig.priority.desc()).all()
        
        for config in price_configs:
            if config.day_of_week is not None and config.day_of_week != query_date.weekday():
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
