from flask import request
from flask_restful import Resource
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity
from app import db
from app.models import User

class UserRegister(Resource):
    def post(self):
        data = request.get_json()
        
        if not data or not data.get('username') or not data.get('password') or not data.get('phone'):
            return {'message': '用户名、密码和手机号不能为空'}, 400
        
        if User.query.filter_by(username=data['username']).first():
            return {'message': '用户名已存在'}, 400
        
        if User.query.filter_by(phone=data['phone']).first():
            return {'message': '手机号已注册'}, 400
        
        user = User(
            username=data['username'],
            phone=data['phone'],
            is_admin=data.get('is_admin', False)
        )
        user.set_password(data['password'])
        
        db.session.add(user)
        db.session.commit()
        
        return {'message': '注册成功', 'user': user.to_dict()}, 201

class UserLogin(Resource):
    def post(self):
        data = request.get_json()
        
        if not data or not data.get('username') or not data.get('password'):
            return {'message': '用户名和密码不能为空'}, 400
        
        user = User.query.filter_by(username=data['username']).first()
        
        if not user or not user.check_password(data['password']):
            return {'message': '用户名或密码错误'}, 401
        
        access_token = create_access_token(identity=user.id)
        
        return {
            'message': '登录成功',
            'access_token': access_token,
            'user': user.to_dict()
        }, 200
