from flask import request
from flask_restful import Resource
from flask_jwt_extended import jwt_required, get_jwt_identity
from app import db
from app.models import Court

class CourtList(Resource):
    def get(self):
        court_type = request.args.get('court_type')
        is_active = request.args.get('is_active')
        
        query = Court.query
        
        if court_type:
            query = query.filter_by(court_type=court_type)
        
        if is_active is not None:
            query = query.filter_by(is_active=is_active.lower() == 'true')
        
        courts = query.all()
        
        return {
            'courts': [court.to_dict() for court in courts],
            'total': len(courts)
        }, 200
    
    @jwt_required()
    def post(self):
        from app.models import User
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user or not user.is_admin:
            return {'message': '权限不足'}, 403
        
        data = request.get_json()
        
        if not data or not data.get('name') or not data.get('court_type'):
            return {'message': '场地名称和类型不能为空'}, 400
        
        court = Court(
            name=data['name'],
            court_type=data['court_type'],
            location=data.get('location', ''),
            description=data.get('description'),
            capacity=data.get('capacity', 1),
            base_price=data.get('base_price', 0),
            is_active=data.get('is_active', True)
        )
        
        db.session.add(court)
        db.session.commit()
        
        return {'message': '场地创建成功', 'court': court.to_dict()}, 201

class CourtDetail(Resource):
    def get(self, court_id):
        court = Court.query.get(court_id)
        
        if not court:
            return {'message': '场地不存在'}, 404
        
        return {'court': court.to_dict()}, 200
    
    @jwt_required()
    def put(self, court_id):
        from app.models import User
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user or not user.is_admin:
            return {'message': '权限不足'}, 403
        
        court = Court.query.get(court_id)
        
        if not court:
            return {'message': '场地不存在'}, 404
        
        data = request.get_json()
        
        if data.get('name'):
            court.name = data['name']
        if data.get('court_type'):
            court.court_type = data['court_type']
        if data.get('location'):
            court.location = data['location']
        if 'description' in data:
            court.description = data['description']
        if data.get('capacity'):
            court.capacity = data['capacity']
        if data.get('base_price'):
            court.base_price = data['base_price']
        if 'is_active' in data:
            court.is_active = data['is_active']
        
        db.session.commit()
        
        return {'message': '场地更新成功', 'court': court.to_dict()}, 200
    
    @jwt_required()
    def delete(self, court_id):
        from app.models import User
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user or not user.is_admin:
            return {'message': '权限不足'}, 403
        
        court = Court.query.get(court_id)
        
        if not court:
            return {'message': '场地不存在'}, 404
        
        db.session.delete(court)
        db.session.commit()
        
        return {'message': '场地删除成功'}, 200
