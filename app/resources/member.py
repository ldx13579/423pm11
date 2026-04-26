from datetime import datetime, date, timedelta
from flask import request, current_app
from flask_restful import Resource
from flask_jwt_extended import jwt_required, get_jwt_identity
from sqlalchemy.orm import joinedload
from app import db
from app.models import (
    User, PointHistory, PointType,
    Coupon, UserCoupon, UserCouponStatus, CouponRedeem,
    MemberLevel, MEMBER_LEVEL_CONFIG, get_member_level, calculate_earned_points,
    Booking, BookingStatus
)

class MemberInfo(Resource):
    @jwt_required()
    def get(self):
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return {'message': '用户不存在'}, 404
        
        level_code, level_config = user.get_member_level()
        
        active_coupons = UserCoupon.query.filter(
            UserCoupon.user_id == user_id,
            UserCoupon.status == UserCouponStatus.UNUSED
        ).options(joinedload(UserCoupon.coupon)).all()
        
        valid_coupons = [uc for uc in active_coupons if uc.is_valid()]
        
        return {
            'user': user.to_dict(include_points=True),
            'points': {
                'current': user.points_current,
                'total_earned': user.points_total_earned
            },
            'member_level': {
                'code': level_code,
                'name': level_config['name'],
                'min_points': level_config['min_points'],
                'discount_rate': level_config['discount_rate']
            },
            'coupons': {
                'total_available': len(valid_coupons)
            }
        }, 200

class PointHistoryList(Resource):
    @jwt_required()
    def get(self):
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return {'message': '用户不存在'}, 404
        
        history_type = request.args.get('type')
        page = max(1, request.args.get('page', 1, type=int))
        max_page_size = current_app.config.get('MAX_PAGE_SIZE', 100)
        default_page_size = current_app.config.get('DEFAULT_PAGE_SIZE', 20)
        per_page = request.args.get('per_page', default_page_size, type=int)
        per_page = max(1, min(per_page, max_page_size))
        
        query = PointHistory.query.filter_by(user_id=user_id)
        
        if history_type:
            query = query.filter_by(history_type=history_type)
        
        query = query.order_by(PointHistory.created_at.desc())
        pagination = query.paginate(page=page, per_page=per_page, error_out=False)
        
        return {
            'current_points': user.points_current,
            'total_earned': user.points_total_earned,
            'histories': [h.to_dict() for h in pagination.items],
            'total': pagination.total,
            'page': page,
            'per_page': per_page,
            'pages': pagination.pages
        }, 200

class CouponList(Resource):
    def get(self):
        is_active = request.args.get('is_active', 'true').lower() == 'true'
        is_available = request.args.get('is_available', 'false').lower() == 'true'
        court_type = request.args.get('court_type')
        
        query = Coupon.query
        
        if is_active:
            query = query.filter_by(is_active=True)
        
        if is_available:
            now = datetime.utcnow()
            query = query.filter(
                Coupon.valid_from <= now,
                Coupon.valid_to >= now,
                Coupon.used_quantity < Coupon.total_quantity
            )
        
        if court_type:
            query = query.filter(
                db.or_(
                    Coupon.applicable_court_types == None,
                    Coupon.applicable_court_types == '',
                    Coupon.applicable_court_types.like(f'%{court_type}%')
                )
            )
        
        query = query.order_by(Coupon.created_at.desc())
        
        coupons = query.all()
        
        return {
            'coupons': [c.to_dict() for c in coupons],
            'total': len(coupons)
        }, 200
    
    @jwt_required()
    def post(self):
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user or not user.is_admin:
            return {'message': '权限不足'}, 403
        
        data = request.get_json()
        
        required_fields = ['name', 'code', 'discount_type', 'discount_value', 'valid_from', 'valid_to']
        for field in required_fields:
            if field not in data:
                return {'message': f'{field} 不能为空'}, 400
        
        if Coupon.query.filter_by(code=data['code']).first():
            return {'message': '优惠券码已存在'}, 400
        
        try:
            valid_from = datetime.fromisoformat(data['valid_from'].replace('Z', '+00:00'))
            valid_to = datetime.fromisoformat(data['valid_to'].replace('Z', '+00:00'))
        except ValueError:
            return {'message': '日期格式错误，应为 ISO 格式'}, 400
        
        if data['discount_type'] not in ['fixed', 'percentage']:
            return {'message': '折扣类型只能是 fixed 或 percentage'}, 400
        
        applicable_types = data.get('applicable_court_types', [])
        if isinstance(applicable_types, list):
            import json
            applicable_court_types = json.dumps(applicable_types, ensure_ascii=False)
        else:
            applicable_court_types = applicable_types
        
        coupon = Coupon(
            name=data['name'],
            code=data['code'],
            discount_type=data['discount_type'],
            discount_value=data['discount_value'],
            min_order_value=data.get('min_order_value', 0),
            max_discount_amount=data.get('max_discount_amount'),
            valid_from=valid_from,
            valid_to=valid_to,
            total_quantity=data.get('total_quantity', 1),
            used_quantity=0,
            per_user_limit=data.get('per_user_limit'),
            applicable_court_types=applicable_court_types,
            is_active=data.get('is_active', True)
        )
        
        db.session.add(coupon)
        db.session.commit()
        
        return {'message': '优惠券创建成功', 'coupon': coupon.to_dict()}, 201

class UserCouponList(Resource):
    @jwt_required()
    def get(self):
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return {'message': '用户不存在'}, 404
        
        status = request.args.get('status')
        only_valid = request.args.get('only_valid', 'false').lower() == 'true'
        
        query = UserCoupon.query.filter_by(user_id=user_id).options(joinedload(UserCoupon.coupon))
        
        if status:
            query = query.filter_by(status=status)
        
        query = query.order_by(UserCoupon.created_at.desc())
        user_coupons = query.all()
        
        if only_valid:
            user_coupons = [uc for uc in user_coupons if uc.is_valid()]
        
        return {
            'user_coupons': [uc.to_dict() for uc in user_coupons],
            'total': len(user_coupons)
        }, 200

class CouponRedeemResource(Resource):
    @jwt_required()
    def post(self):
        user_id = get_jwt_identity()
        
        data = request.get_json()
        
        if not data or not data.get('coupon_id'):
            return {'message': '优惠券ID不能为空'}, 400
        
        try:
            db.session.begin_nested()
            
            user = User.query.filter_by(id=user_id).with_for_update().first()
            
            if not user:
                db.session.rollback()
                return {'message': '用户不存在'}, 404
            
            coupon = Coupon.query.filter_by(id=data['coupon_id']).with_for_update().first()
            
            if not coupon:
                db.session.rollback()
                return {'message': '优惠券不存在'}, 404
            
            if not coupon.is_valid(user_id):
                db.session.rollback()
                return {'message': '优惠券不可用或已过期'}, 400
            
            if coupon.per_user_limit:
                user_count = UserCoupon.query.filter_by(
                    user_id=user_id,
                    coupon_id=coupon.id
                ).count()
                if user_count >= coupon.per_user_limit:
                    db.session.rollback()
                    return {'message': '已达到领取上限'}, 400
            
            if coupon.used_quantity >= coupon.total_quantity:
                db.session.rollback()
                return {'message': '优惠券已被领完'}, 400
            
            points_required = data.get('points_required', 0)
            if points_required > 0:
                if user.points_current < points_required:
                    db.session.rollback()
                    return {
                        'message': f'积分不足，需要 {points_required} 积分，当前 {user.points_current} 积分'
                    }, 400
                
                user.deduct_points(
                    points=points_required,
                    description=f'兑换优惠券 {coupon.name}，消耗 {points_required} 积分',
                    reference_id=coupon.id,
                    reference_type='coupon_redeem',
                    history_type=PointType.SPEND
                )
            
            user_coupon = UserCoupon(
                user_id=user_id,
                coupon_id=coupon.id,
                status=UserCouponStatus.UNUSED,
                acquired_at=datetime.utcnow()
            )
            db.session.add(user_coupon)
            
            coupon_redeem = CouponRedeem(
                coupon_id=coupon.id,
                user_id=user_id,
                points_used=points_required
            )
            db.session.add(coupon_redeem)
            
            coupon.used_quantity += 1
            
            db.session.commit()
            
            return {
                'message': '优惠券领取成功',
                'user_coupon': user_coupon.to_dict(),
                'points_used': points_required,
                'remaining_points': user.points_current
            }, 200
            
        except Exception as e:
            db.session.rollback()
            return {'message': f'领取失败: {str(e)}'}, 500

class CouponCalculate(Resource):
    @jwt_required()
    def post(self):
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return {'message': '用户不存在'}, 404
        
        data = request.get_json()
        
        if not data or not data.get('user_coupon_id') or not data.get('original_price'):
            return {'message': '优惠券ID和原价不能为空'}, 400
        
        user_coupon = UserCoupon.query.options(joinedload(UserCoupon.coupon)).filter_by(
            id=data['user_coupon_id'],
            user_id=user_id
        ).first()
        
        if not user_coupon:
            return {'message': '优惠券不存在'}, 404
        
        if not user_coupon.is_valid():
            return {'message': '优惠券不可用或已过期'}, 400
        
        coupon = user_coupon.coupon
        original_price = data['original_price']
        
        court_type = data.get('court_type')
        if court_type:
            applicable_types = coupon.get_applicable_court_types()
            if applicable_types and court_type not in applicable_types:
                return {'message': '优惠券不适用于该场地类型'}, 400
        
        discount = coupon.calculate_discount(original_price)
        final_price = original_price - discount
        
        return {
            'original_price': original_price,
            'discount': discount,
            'final_price': final_price,
            'coupon': {
                'id': coupon.id,
                'name': coupon.name,
                'discount_type': coupon.discount_type,
                'discount_value': coupon.discount_value,
                'min_order_value': coupon.min_order_value
            }
        }, 200
