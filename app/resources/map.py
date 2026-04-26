from datetime import datetime, date, timedelta
from flask import request, current_app
from flask_restful import Resource
from flask_jwt_extended import jwt_required, get_jwt_identity
from sqlalchemy.orm import joinedload
from app import db
from app.models import (
    User, Court, TimeSlot, Booking, BookingStatus,
    SpecialDate, Coach, CoachBooking, CoachBookingStatus
)

class CourtStatus:
    AVAILABLE = 'available'
    OCCUPIED = 'occupied'
    MAINTENANCE = 'maintenance'
    LOCKED = 'locked'

class CourtMapResource(Resource):
    def get(self):
        date_str = request.args.get('date')
        court_type = request.args.get('court_type')
        location = request.args.get('location')
        
        if not date_str:
            date_str = date.today().isoformat()
        
        try:
            query_date = datetime.strptime(date_str, '%Y-%m-%d').date()
        except ValueError:
            return {'message': '日期格式错误，应为 YYYY-MM-DD'}, 400
        
        special_date = SpecialDate.query.filter_by(date=query_date).first()
        
        court_query = Court.query.filter_by(is_active=True)
        
        if court_type:
            court_query = court_query.filter_by(court_type=court_type)
        
        if location:
            court_query = court_query.filter(Court.location.like(f'%{location}%'))
        
        courts = court_query.order_by(Court.court_type, Court.name).all()
        
        day_of_week = query_date.weekday()
        slots = TimeSlot.query.filter_by(
            day_of_week=day_of_week,
            is_active=True
        ).order_by(TimeSlot.start_time).all()
        
        bookings = Booking.query.filter(
            Booking.booking_date == query_date,
            Booking.status.in_([BookingStatus.LOCKED, BookingStatus.PAID])
        ).options(joinedload(Booking.court), joinedload(Booking.slot)).all()
        
        court_bookings = {}
        for booking in bookings:
            key = (booking.court_id, booking.slot_id)
            if key not in court_bookings:
                court_bookings[key] = []
            court_bookings[key].append(booking)
        
        coach_bookings = CoachBooking.query.filter(
            CoachBooking.booking_date == query_date,
            CoachBooking.status.in_([CoachBookingStatus.LOCKED, CoachBookingStatus.CONFIRMED, CoachBookingStatus.PAID])
        ).all()
        
        court_coach_bookings = {}
        for cb in coach_bookings:
            if cb.court_booking_id:
                if cb.court_booking_id not in court_coach_bookings:
                    court_coach_bookings[cb.court_booking_id] = []
                court_coach_bookings[cb.court_booking_id].append(cb)
        
        map_data = {
            'date': date_str,
            'day_of_week': day_of_week,
            'is_bookable': special_date.is_bookable if special_date else True,
            'special_date': special_date.to_dict() if special_date else None,
            'slots': [slot.to_dict() for slot in slots],
            'courts': []
        }
        
        for court in courts:
            court_data = court.to_dict()
            
            if not special_date and court.is_active:
                court_data['overall_status'] = CourtStatus.AVAILABLE
            elif special_date and special_date.date_type == 'maintenance':
                court_data['overall_status'] = CourtStatus.MAINTENANCE
            else:
                court_data['overall_status'] = CourtStatus.AVAILABLE
            
            court_data['slot_statuses'] = []
            court_data['bookings'] = []
            
            for slot in slots:
                key = (court.id, slot.id)
                slot_bookings = court_bookings.get(key, [])
                
                status = CourtStatus.AVAILABLE
                booking_info = None
                
                for booking in slot_bookings:
                    booking_info = {
                        'booking_id': booking.id,
                        'status': booking.status,
                        'user_id': booking.user_id,
                        'locked_at': booking.locked_at.isoformat() if booking.locked_at else None,
                        'paid_at': booking.paid_at.isoformat() if booking.paid_at else None
                    }
                    
                    coach_bookings_for_booking = court_coach_bookings.get(booking.id, [])
                    if coach_bookings_for_booking:
                        booking_info['has_coach'] = True
                        booking_info['coach_ids'] = [cb.coach_id for cb in coach_bookings_for_booking]
                    
                    if booking.status == BookingStatus.PAID:
                        status = CourtStatus.OCCUPIED
                    elif booking.status == BookingStatus.LOCKED:
                        if booking.is_expired(current_app.config['BOOKING_LOCK_MINUTES']):
                            status = CourtStatus.AVAILABLE
                            booking_info = None
                        else:
                            status = CourtStatus.LOCKED
                    
                    break
                
                slot_status = {
                    'slot_id': slot.id,
                    'slot_name': slot.slot_name,
                    'start_time': str(slot.start_time),
                    'end_time': str(slot.end_time),
                    'status': status,
                    'booking': booking_info
                }
                
                court_data['slot_statuses'].append(slot_status)
                
                if booking_info:
                    court_data['bookings'].append({
                        'slot': slot.to_dict(),
                        'booking': booking_info,
                        'status': status
                    })
            
            court_available_count = sum(1 for s in court_data['slot_statuses'] if s['status'] == CourtStatus.AVAILABLE)
            court_locked_count = sum(1 for s in court_data['slot_statuses'] if s['status'] == CourtStatus.LOCKED)
            court_occupied_count = sum(1 for s in court_data['slot_statuses'] if s['status'] == CourtStatus.OCCUPIED)
            
            court_data['stats'] = {
                'total_slots': len(slots),
                'available': court_available_count,
                'locked': court_locked_count,
                'occupied': court_occupied_count
            }
            
            if court_data['stats']['occupied'] == len(slots) and special_date and special_date.date_type == 'maintenance':
                court_data['overall_status'] = CourtStatus.MAINTENANCE
            elif court_data['stats']['occupied'] > 0:
                court_data['overall_status'] = CourtStatus.OCCUPIED
            elif court_data['stats']['locked'] > 0:
                court_data['overall_status'] = CourtStatus.LOCKED
            
            map_data['courts'].append(court_data)
        
        total_courts = len(courts)
        courts_with_bookings = sum(1 for c in map_data['courts'] if c['stats']['occupied'] > 0 or c['stats']['locked'] > 0)
        total_available_slots = sum(c['stats']['available'] for c in map_data['courts'])
        total_occupied_slots = sum(c['stats']['occupied'] for c in map_data['courts'])
        total_locked_slots = sum(c['stats']['locked'] for c in map_data['courts'])
        
        map_data['summary'] = {
            'total_courts': total_courts,
            'courts_with_bookings': courts_with_bookings,
            'courts_available': total_courts - courts_with_bookings if courts_with_bookings < total_courts else 0,
            'total_slots': len(slots) * total_courts if slots else 0,
            'available_slots': total_available_slots,
            'occupied_slots': total_occupied_slots,
            'locked_slots': total_locked_slots
        }
        
        court_types = {}
        for court in courts:
            if court.court_type not in court_types:
                court_types[court.court_type] = {
                    'type': court.court_type,
                    'count': 0,
                    'available': 0,
                    'partially_available': 0,
                    'fully_occupied': 0
                }
            
            court_types[court.court_type]['count'] += 1
            
            court_in_map = next((c for c in map_data['courts'] if c['id'] == court.id), None)
            if court_in_map:
                if court_in_map['stats']['occupied'] == len(slots):
                    court_types[court.court_type]['fully_occupied'] += 1
                elif court_in_map['stats']['occupied'] > 0 or court_in_map['stats']['locked'] > 0:
                    court_types[court.court_type]['partially_available'] += 1
                else:
                    court_types[court.court_type]['available'] += 1
        
        map_data['court_types'] = list(court_types.values())
        
        return map_data, 200

class CourtFloorPlanResource(Resource):
    def get(self):
        date_str = request.args.get('date')
        floor = request.args.get('floor')
        
        if not date_str:
            date_str = date.today().isoformat()
        
        try:
            query_date = datetime.strptime(date_str, '%Y-%m-%d').date()
        except ValueError:
            return {'message': '日期格式错误，应为 YYYY-MM-DD'}, 400
        
        day_of_week = query_date.weekday()
        
        courts = Court.query.filter_by(is_active=True).all()
        
        if floor:
            courts = [c for c in courts if floor in c.location]
        
        floors = {}
        for court in courts:
            floor_name = self._extract_floor(court.location)
            if floor_name not in floors:
                floors[floor_name] = {
                    'floor': floor_name,
                    'courts': [],
                    'layout': {}
                }
            floors[floor_name]['courts'].append(court)
        
        slots = TimeSlot.query.filter_by(
            day_of_week=day_of_week,
            is_active=True
        ).order_by(TimeSlot.start_time).all()
        
        bookings = Booking.query.filter(
            Booking.booking_date == query_date,
            Booking.status.in_([BookingStatus.LOCKED, BookingStatus.PAID])
        ).all()
        
        court_bookings = {}
        for booking in bookings:
            key = (booking.court_id, booking.slot_id)
            if key not in court_bookings:
                court_bookings[key] = []
            court_bookings[key].append(booking)
        
        for floor_name, floor_data in floors.items():
            for court in floor_data['courts']:
                court_layout = self._get_court_layout(court)
                
                court_slot_statuses = []
                for slot in slots:
                    key = (court.id, slot.id)
                    slot_bookings = court_bookings.get(key, [])
                    
                    status = CourtStatus.AVAILABLE
                    
                    for booking in slot_bookings:
                        if booking.status == BookingStatus.PAID:
                            status = CourtStatus.OCCUPIED
                        elif booking.status == BookingStatus.LOCKED:
                            if not booking.is_expired(current_app.config['BOOKING_LOCK_MINUTES']):
                                status = CourtStatus.LOCKED
                        break
                    
                    court_slot_statuses.append({
                        'slot_id': slot.id,
                        'slot_name': slot.slot_name,
                        'start_time': str(slot.start_time),
                        'end_time': str(slot.end_time),
                        'status': status
                    })
                
                floor_data['layout'][court.id] = {
                    'court': court.to_dict(),
                    'layout_position': court_layout,
                    'slot_statuses': court_slot_statuses,
                    'current_status': self._get_current_status(court_slot_statuses)
                }
        
        result = {
            'date': date_str,
            'day_of_week': day_of_week,
            'floors': list(floors.values()),
            'slots': [slot.to_dict() for slot in slots],
            'status_legend': {
                CourtStatus.AVAILABLE: '空闲',
                CourtStatus.LOCKED: '已锁定',
                CourtStatus.OCCUPIED: '已占用',
                CourtStatus.MAINTENANCE: '维护中'
            }
        }
        
        return result, 200
    
    def _extract_floor(self, location):
        if '一楼' in location or '1楼' in location or 'F1' in location:
            return '1楼'
        elif '二楼' in location or '2楼' in location or 'F2' in location:
            return '2楼'
        elif '三楼' in location or '3楼' in location or 'F3' in location:
            return '3楼'
        elif '室外' in location:
            return '室外'
        else:
            return '其他'
    
    def _get_court_layout(self, court):
        layout_map = {
            1: {'row': 0, 'col': 0},
            2: {'row': 0, 'col': 1},
            3: {'row': 1, 'col': 0},
            4: {'row': 1, 'col': 1},
            5: {'row': 2, 'col': 0},
            6: {'row': 2, 'col': 1},
        }
        
        return layout_map.get(court.id % 10, {'row': court.id // 3, 'col': court.id % 3})
    
    def _get_current_status(self, slot_statuses):
        now = datetime.now().time()
        
        for slot_status in slot_statuses:
            try:
                start_time = datetime.strptime(slot_status['start_time'], '%H:%M:%S').time()
                end_time = datetime.strptime(slot_status['end_time'], '%H:%M:%S').time()
                
                if start_time <= now <= end_time:
                    return slot_status['status']
            except:
                continue
        
        return CourtStatus.AVAILABLE
