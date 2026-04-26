from datetime import datetime
from flask import request
from flask_restful import Resource
from flask_jwt_extended import jwt_required, get_jwt_identity
from app import db
from app.models import User, SpecialDate, PriceConfig
from app.models.special_date import SpecialDateType

class SpecialDateList(Resource):
    @jwt_required()
    def get(self):
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return {'message': '用户不存在'}, 404
        
        date_type = request.args.get('date_type')
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        
        query = SpecialDate.query
        
        if date_type:
            query = query.filter_by(date_type=date_type)
        
        if start_date:
            try:
                start = datetime.strptime(start_date, '%Y-%m-%d').date()
                query = query.filter(SpecialDate.date >= start)
            except ValueError:
                pass
        
        if end_date:
            try:
                end = datetime.strptime(end_date, '%Y-%m-%d').date()
                query = query.filter(SpecialDate.date <= end)
            except ValueError:
                pass
        
        special_dates = query.order_by(SpecialDate.date).all()
        
        return {
            'special_dates': [sd.to_dict() for sd in special_dates],
            'total': len(special_dates)
        }, 200
    
    @jwt_required()
    def post(self):
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user or not user.is_admin:
            return {'message': '权限不足'}, 403
        
        data = request.get_json()
        
        if not data or not data.get('date') or not data.get('date_type') or not data.get('name'):
            return {'message': '日期、类型和名称不能为空'}, 400
        
        try:
            date_val = datetime.strptime(data['date'], '%Y-%m-%d').date()
        except ValueError:
            return {'message': '日期格式错误，应为YYYY-MM-DD'}, 400
        
        if data['date_type'] not in [SpecialDateType.HOLIDAY, SpecialDateType.MAINTENANCE, SpecialDateType.SPECIAL]:
            return {'message': '日期类型无效'}, 400
        
        existing = SpecialDate.query.filter_by(date=date_val).first()
        if existing:
            return {'message': '该日期已存在配置'}, 400
        
        special_date = SpecialDate(
            date=date_val,
            date_type=data['date_type'],
            name=data['name'],
            is_bookable=data.get('is_bookable', True),
            price_multiplier=data.get('price_multiplier', 1.0),
            description=data.get('description')
        )
        
        db.session.add(special_date)
        db.session.commit()
        
        return {'message': '特殊日期配置创建成功', 'special_date': special_date.to_dict()}, 201

class SpecialDateDetail(Resource):
    @jwt_required()
    def get(self, date_id):
        special_date = SpecialDate.query.get(date_id)
        
        if not special_date:
            return {'message': '特殊日期配置不存在'}, 404
        
        return {'special_date': special_date.to_dict()}, 200
    
    @jwt_required()
    def put(self, date_id):
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user or not user.is_admin:
            return {'message': '权限不足'}, 403
        
        special_date = SpecialDate.query.get(date_id)
        
        if not special_date:
            return {'message': '特殊日期配置不存在'}, 404
        
        data = request.get_json()
        
        if data.get('date'):
            try:
                date_val = datetime.strptime(data['date'], '%Y-%m-%d').date()
                existing = SpecialDate.query.filter(
                    SpecialDate.date == date_val,
                    SpecialDate.id != date_id
                ).first()
                if existing:
                    return {'message': '该日期已存在配置'}, 400
                special_date.date = date_val
            except ValueError:
                return {'message': '日期格式错误，应为YYYY-MM-DD'}, 400
        
        if data.get('date_type'):
            if data['date_type'] not in [SpecialDateType.HOLIDAY, SpecialDateType.MAINTENANCE, SpecialDateType.SPECIAL]:
                return {'message': '日期类型无效'}, 400
            special_date.date_type = data['date_type']
        
        if data.get('name'):
            special_date.name = data['name']
        if 'is_bookable' in data:
            special_date.is_bookable = data['is_bookable']
        if data.get('price_multiplier') is not None:
            special_date.price_multiplier = data['price_multiplier']
        if 'description' in data:
            special_date.description = data['description']
        
        db.session.commit()
        
        return {'message': '特殊日期配置更新成功', 'special_date': special_date.to_dict()}, 200
    
    @jwt_required()
    def delete(self, date_id):
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user or not user.is_admin:
            return {'message': '权限不足'}, 403
        
        special_date = SpecialDate.query.get(date_id)
        
        if not special_date:
            return {'message': '特殊日期配置不存在'}, 404
        
        db.session.delete(special_date)
        db.session.commit()
        
        return {'message': '特殊日期配置删除成功'}, 200

class PriceConfigList(Resource):
    @jwt_required()
    def get(self):
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return {'message': '用户不存在'}, 404
        
        court_type = request.args.get('court_type')
        is_active = request.args.get('is_active')
        
        query = PriceConfig.query
        
        if court_type:
            query = query.filter_by(court_type=court_type)
        
        if is_active is not None:
            query = query.filter_by(is_active=is_active.lower() == 'true')
        
        price_configs = query.order_by(PriceConfig.priority.desc()).all()
        
        return {
            'price_configs': [pc.to_dict() for pc in price_configs],
            'total': len(price_configs)
        }, 200
    
    @jwt_required()
    def post(self):
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user or not user.is_admin:
            return {'message': '权限不足'}, 403
        
        data = request.get_json()
        
        if not data or not data.get('name') or not data.get('court_type'):
            return {'message': '名称和场地类型不能为空'}, 400
        
        if not data.get('price') and not data.get('price_multiplier'):
            return {'message': '价格或价格倍率至少需设置一个'}, 400
        
        price_config = PriceConfig(
            name=data['name'],
            court_type=data['court_type'],
            day_of_week=data.get('day_of_week'),
            slot_id=data.get('slot_id'),
            price=data.get('price'),
            price_multiplier=data.get('price_multiplier', 1.0),
            is_active=data.get('is_active', True),
            priority=data.get('priority', 0),
            description=data.get('description')
        )
        
        db.session.add(price_config)
        db.session.commit()
        
        return {'message': '价格配置创建成功', 'price_config': price_config.to_dict()}, 201

class PriceConfigDetail(Resource):
    @jwt_required()
    def get(self, config_id):
        price_config = PriceConfig.query.get(config_id)
        
        if not price_config:
            return {'message': '价格配置不存在'}, 404
        
        return {'price_config': price_config.to_dict()}, 200
    
    @jwt_required()
    def put(self, config_id):
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user or not user.is_admin:
            return {'message': '权限不足'}, 403
        
        price_config = PriceConfig.query.get(config_id)
        
        if not price_config:
            return {'message': '价格配置不存在'}, 404
        
        data = request.get_json()
        
        if data.get('name'):
            price_config.name = data['name']
        if data.get('court_type'):
            price_config.court_type = data['court_type']
        if 'day_of_week' in data:
            price_config.day_of_week = data['day_of_week']
        if 'slot_id' in data:
            price_config.slot_id = data['slot_id']
        if 'price' in data:
            price_config.price = data['price']
        if 'price_multiplier' in data:
            price_config.price_multiplier = data['price_multiplier']
        if 'is_active' in data:
            price_config.is_active = data['is_active']
        if 'priority' in data:
            price_config.priority = data['priority']
        if 'description' in data:
            price_config.description = data['description']
        
        db.session.commit()
        
        return {'message': '价格配置更新成功', 'price_config': price_config.to_dict()}, 200
    
    @jwt_required()
    def delete(self, config_id):
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user or not user.is_admin:
            return {'message': '权限不足'}, 403
        
        price_config = PriceConfig.query.get(config_id)
        
        if not price_config:
            return {'message': '价格配置不存在'}, 404
        
        db.session.delete(price_config)
        db.session.commit()
        
        return {'message': '价格配置删除成功'}, 200
