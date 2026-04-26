from datetime import datetime, date, timedelta, time
from flask import request, current_app
from flask_restful import Resource
from flask_jwt_extended import jwt_required, get_jwt_identity
from sqlalchemy.orm import joinedload
from app import db
from app.models import (
    User, Court, TimeSlot, Booking, BookingStatus, SpecialDate,
    TeamInvitation, TeamInvitationStatus, TeamMember, TeamMemberStatus
)

class TeamInvitationList(Resource):
    @jwt_required()
    def get(self):
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return {'message': '用户不存在'}, 404
        
        status = request.args.get('status')
        court_type = request.args.get('court_type')
        include_my = request.args.get('include_my', 'true').lower() == 'true'
        include_joined = request.args.get('include_joined', 'true').lower() == 'true'
        page = max(1, request.args.get('page', 1, type=int))
        max_page_size = current_app.config.get('MAX_PAGE_SIZE', 100)
        default_page_size = current_app.config.get('DEFAULT_PAGE_SIZE', 20)
        per_page = request.args.get('per_page', default_page_size, type=int)
        per_page = max(1, min(per_page, max_page_size))
        
        query = TeamInvitation.query.options(
            joinedload(TeamInvitation.members)
        )
        
        filters = []
        
        if status:
            filters.append(TeamInvitation.status == status)
        else:
            filters.append(TeamInvitation.status == TeamInvitationStatus.OPEN)
        
        if court_type:
            filters.append(TeamInvitation.court_type == court_type)
        
        today = date.today()
        filters.append(TeamInvitation.preferred_date >= today)
        
        if filters:
            query = query.filter(*filters)
        
        if include_my and include_joined:
            pass
        elif include_my:
            query = query.filter(TeamInvitation.creator_id == user_id)
        elif include_joined:
            joined_invitation_ids = db.session.query(TeamMember.invitation_id).filter(
                TeamMember.user_id == user_id,
                TeamMember.status.notin_([TeamMemberStatus.CANCELLED, TeamMemberStatus.REJECTED])
            ).subquery()
            query = query.filter(
                db.or_(
                    TeamInvitation.creator_id == user_id,
                    TeamInvitation.id.in_(joined_invitation_ids)
                )
            )
        
        query = query.order_by(TeamInvitation.created_at.desc())
        pagination = query.paginate(page=page, per_page=per_page, error_out=False)
        
        invitations = []
        for inv in pagination.items:
            inv_dict = inv.to_dict(include_members=True)
            
            is_creator = inv.creator_id == user_id
            is_joined = any(m.user_id == user_id and m.status not in [TeamMemberStatus.CANCELLED, TeamMemberStatus.REJECTED] for m in inv.members)
            
            inv_dict['is_creator'] = is_creator
            inv_dict['is_joined'] = is_joined
            inv_dict['can_join'] = inv.can_join(user_id)
            
            invitations.append(inv_dict)
        
        return {
            'invitations': invitations,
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
        
        required_fields = ['court_type', 'preferred_date', 'target_players_count']
        for field in required_fields:
            if field not in data:
                return {'message': f'{field} 不能为空'}, 400
        
        try:
            preferred_date = datetime.strptime(data['preferred_date'], '%Y-%m-%d').date()
        except ValueError:
            return {'message': '日期格式错误，应为 YYYY-MM-DD'}, 400
        
        if preferred_date < date.today():
            return {'message': '不能选择过去的日期'}, 400
        
        expires_hours = data.get('expires_hours', 24)
        expires_at = datetime.utcnow() + timedelta(hours=expires_hours)
        
        target_players = data.get('target_players_count', 4)
        if target_players < 2:
            return {'message': '目标人数至少为2人'}, 400
        
        invitation = TeamInvitation(
            creator_id=user_id,
            court_type=data['court_type'],
            preferred_date=preferred_date,
            preferred_time_start=None,
            preferred_time_end=None,
            target_players_count=target_players,
            current_players_count=1,
            status=TeamInvitationStatus.OPEN,
            description=data.get('description'),
            skill_level=data.get('skill_level'),
            expires_at=expires_at
        )
        
        db.session.add(invitation)
        db.session.flush()
        
        team_member = TeamMember(
            invitation_id=invitation.id,
            user_id=user_id,
            status=TeamMemberStatus.CONFIRMED,
            confirmed_at=datetime.utcnow()
        )
        db.session.add(team_member)
        
        db.session.commit()
        
        return {
            'message': '组队邀请创建成功',
            'invitation': invitation.to_dict(include_members=True)
        }, 201

class TeamInvitationDetail(Resource):
    @jwt_required()
    def get(self, invitation_id):
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return {'message': '用户不存在'}, 404
        
        invitation = TeamInvitation.query.options(
            joinedload(TeamInvitation.members)
        ).filter_by(id=invitation_id).first()
        
        if not invitation:
            return {'message': '组队邀请不存在'}, 404
        
        inv_dict = invitation.to_dict(include_members=True)
        
        is_creator = invitation.creator_id == user_id
        is_joined = any(m.user_id == user_id and m.status not in [TeamMemberStatus.CANCELLED, TeamMemberStatus.REJECTED] for m in invitation.members)
        
        inv_dict['is_creator'] = is_creator
        inv_dict['is_joined'] = is_joined
        inv_dict['can_join'] = invitation.can_join(user_id)
        
        return {'invitation': inv_dict}, 200
    
    @jwt_required()
    def put(self, invitation_id):
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return {'message': '用户不存在'}, 404
        
        invitation = TeamInvitation.query.filter_by(id=invitation_id).first()
        
        if not invitation:
            return {'message': '组队邀请不存在'}, 404
        
        if invitation.creator_id != user_id:
            return {'message': '只能修改自己创建的邀请'}, 403
        
        if invitation.status != TeamInvitationStatus.OPEN:
            return {'message': '只能修改状态为 OPEN 的邀请'}, 400
        
        data = request.get_json()
        
        if data.get('description'):
            invitation.description = data['description']
        if data.get('skill_level'):
            invitation.skill_level = data['skill_level']
        if data.get('target_players_count'):
            if data['target_players_count'] < invitation.current_players_count:
                return {'message': '目标人数不能小于当前人数'}, 400
            invitation.target_players_count = data['target_players_count']
        
        db.session.commit()
        
        return {
            'message': '组队邀请更新成功',
            'invitation': invitation.to_dict(include_members=True)
        }, 200
    
    @jwt_required()
    def delete(self, invitation_id):
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return {'message': '用户不存在'}, 404
        
        invitation = TeamInvitation.query.filter_by(id=invitation_id).first()
        
        if not invitation:
            return {'message': '组队邀请不存在'}, 404
        
        if invitation.creator_id != user_id and not user.is_admin:
            return {'message': '权限不足'}, 403
        
        if invitation.status != TeamInvitationStatus.OPEN:
            return {'message': '只能取消状态为 OPEN 的邀请'}, 400
        
        invitation.status = TeamInvitationStatus.CANCELLED
        
        db.session.commit()
        
        return {'message': '组队邀请已取消'}, 200

class TeamInvitationJoin(Resource):
    @jwt_required()
    def post(self, invitation_id):
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return {'message': '用户不存在'}, 404
        
        invitation = TeamInvitation.query.options(
            joinedload(TeamInvitation.members)
        ).filter_by(id=invitation_id).first()
        
        if not invitation:
            return {'message': '组队邀请不存在'}, 404
        
        if not invitation.can_join(user_id):
            return {'message': '无法加入该邀请'}, 400
        
        existing_member = TeamMember.query.filter_by(
            invitation_id=invitation_id,
            user_id=user_id
        ).first()
        
        if existing_member:
            if existing_member.status == TeamMemberStatus.JOINED:
                return {'message': '您已加入该邀请，请等待确认'}, 400
            elif existing_member.status == TeamMemberStatus.CONFIRMED:
                return {'message': '您已是该邀请的成员'}, 400
            elif existing_member.status == TeamMemberStatus.CANCELLED:
                existing_member.status = TeamMemberStatus.JOINED
                existing_member.joined_at = datetime.utcnow()
                existing_member.cancelled_at = None
            else:
                return {'message': '无法加入该邀请'}, 400
        else:
            team_member = TeamMember(
                invitation_id=invitation_id,
                user_id=user_id,
                status=TeamMemberStatus.JOINED
            )
            db.session.add(team_member)
        
        db.session.commit()
        
        return {
            'message': '加入成功，请等待创建者确认',
            'invitation': invitation.to_dict(include_members=True)
        }, 200

class TeamInvitationLeave(Resource):
    @jwt_required()
    def post(self, invitation_id):
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return {'message': '用户不存在'}, 404
        
        invitation = TeamInvitation.query.filter_by(id=invitation_id).first()
        
        if not invitation:
            return {'message': '组队邀请不存在'}, 404
        
        if invitation.creator_id == user_id:
            return {'message': '创建者不能离开，可以取消邀请'}, 400
        
        if invitation.status != TeamInvitationStatus.OPEN:
            return {'message': '邀请已结束'}, 400
        
        team_member = TeamMember.query.filter_by(
            invitation_id=invitation_id,
            user_id=user_id
        ).first()
        
        if not team_member or team_member.status in [TeamMemberStatus.CANCELLED, TeamMemberStatus.REJECTED]:
            return {'message': '您未加入该邀请'}, 400
        
        team_member.status = TeamMemberStatus.CANCELLED
        team_member.cancelled_at = datetime.utcnow()
        
        if team_member.status == TeamMemberStatus.CONFIRMED:
            invitation.current_players_count -= 1
        
        db.session.commit()
        
        return {'message': '已退出该邀请'}, 200

class TeamMemberConfirm(Resource):
    @jwt_required()
    def post(self, invitation_id, member_id):
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return {'message': '用户不存在'}, 404
        
        invitation = TeamInvitation.query.filter_by(id=invitation_id).first()
        
        if not invitation:
            return {'message': '组队邀请不存在'}, 404
        
        if invitation.creator_id != user_id:
            return {'message': '只有创建者可以确认成员'}, 403
        
        if invitation.status != TeamInvitationStatus.OPEN:
            return {'message': '邀请已结束'}, 400
        
        team_member = TeamMember.query.filter_by(
            id=member_id,
            invitation_id=invitation_id
        ).first()
        
        if not team_member:
            return {'message': '成员不存在'}, 404
        
        if team_member.status != TeamMemberStatus.JOINED:
            return {'message': '只能确认状态为 JOINED 的成员'}, 400
        
        if invitation.current_players_count >= invitation.target_players_count:
            return {'message': '已达到目标人数'}, 400
        
        team_member.status = TeamMemberStatus.CONFIRMED
        team_member.confirmed_at = datetime.utcnow()
        invitation.current_players_count += 1
        
        db.session.commit()
        
        return {
            'message': '成员已确认',
            'invitation': invitation.to_dict(include_members=True)
        }, 200

class TeamMatchSlots(Resource):
    @jwt_required()
    def get(self, invitation_id):
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return {'message': '用户不存在'}, 404
        
        invitation = TeamInvitation.query.filter_by(id=invitation_id).first()
        
        if not invitation:
            return {'message': '组队邀请不存在'}, 404
        
        is_member = any(
            m.user_id == user_id and m.status not in [TeamMemberStatus.CANCELLED, TeamMemberStatus.REJECTED]
            for m in invitation.members
        )
        
        if invitation.creator_id != user_id and not is_member:
            return {'message': '只能查看自己参与的邀请的匹配场地'}, 403
        
        if invitation.status != TeamInvitationStatus.OPEN:
            return {'message': '邀请已结束'}, 400
        
        query_date = invitation.preferred_date
        
        if query_date < date.today():
            return {'message': '不能查询过去的日期'}, 400
        
        special_date = SpecialDate.query.filter_by(date=query_date).first()
        
        if special_date and not special_date.is_bookable:
            return {
                'message': f'{special_date.name}不可预约',
                'date': query_date.isoformat(),
                'is_bookable': False,
                'slots': []
            }, 200
        
        day_of_week = query_date.weekday()
        
        courts = Court.query.filter_by(
            is_active=True,
            court_type=invitation.court_type
        ).all()
        
        slots = TimeSlot.query.filter_by(
            day_of_week=day_of_week,
            is_active=True
        ).all()
        
        available_slots = []
        
        for court in courts:
            for slot in slots:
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
                
                available_slots.append({
                    'court': court.to_dict(),
                    'slot': slot.to_dict(),
                    'is_available': is_available,
                    'booking_id': existing_booking.id if existing_booking and not is_available else None
                })
        
        return {
            'invitation_id': invitation_id,
            'date': query_date.isoformat(),
            'court_type': invitation.court_type,
            'available_slots': [s for s in available_slots if s['is_available']],
            'total_available': sum(1 for s in available_slots if s['is_available'])
        }, 200
