from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import JWTManager
from flask_restful import Api
from config import config

db = SQLAlchemy()
jwt = JWTManager()

def create_app(config_name='default'):
    app = Flask(__name__)
    app.config.from_object(config[config_name])
    
    db.init_app(app)
    jwt.init_app(app)
    
    api = Api(app, prefix='/api')
    
    from app.resources.auth import UserLogin, UserRegister
    from app.resources.court import CourtList, CourtDetail
    from app.resources.booking import BookingList, BookingDetail, BookingPayment, BookingCancel
    from app.resources.admin import SpecialDateList, SpecialDateDetail, PriceConfigList, PriceConfigDetail
    from app.resources.slot import AvailableSlots
    
    from app.resources.member import (
        MemberInfo, PointHistoryList, CouponList, 
        UserCouponList, CouponRedeemResource, CouponCalculate
    )
    from app.resources.team import (
        TeamInvitationList, TeamInvitationDetail,
        TeamInvitationJoin, TeamInvitationLeave,
        TeamMemberConfirm, TeamMatchSlots
    )
    from app.resources.coach import (
        CoachList, CoachDetail,
        CoachScheduleList, CoachScheduleDetail,
        CoachBookingList, CoachBookingDetail,
        CoachBookingPayment, CoachBookingCancel,
        CoachReviewList
    )
    from app.resources.map import CourtMapResource, CourtFloorPlanResource
    
    api.add_resource(UserRegister, '/auth/register')
    api.add_resource(UserLogin, '/auth/login')
    
    api.add_resource(CourtList, '/courts')
    api.add_resource(CourtDetail, '/courts/<int:court_id>')
    
    api.add_resource(AvailableSlots, '/slots/available')
    
    api.add_resource(BookingList, '/bookings')
    api.add_resource(BookingDetail, '/bookings/<int:booking_id>')
    api.add_resource(BookingPayment, '/bookings/<int:booking_id>/pay')
    api.add_resource(BookingCancel, '/bookings/<int:booking_id>/cancel')
    
    api.add_resource(SpecialDateList, '/admin/special-dates')
    api.add_resource(SpecialDateDetail, '/admin/special-dates/<int:date_id>')
    api.add_resource(PriceConfigList, '/admin/price-configs')
    api.add_resource(PriceConfigDetail, '/admin/price-configs/<int:config_id>')
    
    api.add_resource(MemberInfo, '/member/info')
    api.add_resource(PointHistoryList, '/member/points/history')
    api.add_resource(CouponList, '/coupons')
    api.add_resource(UserCouponList, '/member/coupons')
    api.add_resource(CouponRedeemResource, '/coupons/redeem')
    api.add_resource(CouponCalculate, '/coupons/calculate')
    
    api.add_resource(TeamInvitationList, '/team/invitations')
    api.add_resource(TeamInvitationDetail, '/team/invitations/<int:invitation_id>')
    api.add_resource(TeamInvitationJoin, '/team/invitations/<int:invitation_id>/join')
    api.add_resource(TeamInvitationLeave, '/team/invitations/<int:invitation_id>/leave')
    api.add_resource(TeamMemberConfirm, '/team/invitations/<int:invitation_id>/members/<int:member_id>/confirm')
    api.add_resource(TeamMatchSlots, '/team/invitations/<int:invitation_id>/match-slots')
    
    api.add_resource(CoachList, '/coaches')
    api.add_resource(CoachDetail, '/coaches/<int:coach_id>')
    api.add_resource(CoachScheduleList, '/coaches/<int:coach_id>/schedules')
    api.add_resource(CoachScheduleDetail, '/coaches/<int:coach_id>/schedules/<int:schedule_id>')
    api.add_resource(CoachBookingList, '/coach-bookings')
    api.add_resource(CoachBookingDetail, '/coach-bookings/<int:booking_id>')
    api.add_resource(CoachBookingPayment, '/coach-bookings/<int:booking_id>/pay')
    api.add_resource(CoachBookingCancel, '/coach-bookings/<int:booking_id>/cancel')
    api.add_resource(CoachReviewList, '/coaches/<int:coach_id>/reviews')
    
    api.add_resource(CourtMapResource, '/courts/map')
    api.add_resource(CourtFloorPlanResource, '/courts/floor-plan')
    
    with app.app_context():
        db.create_all()
    
    return app
