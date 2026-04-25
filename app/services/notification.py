import json
from datetime import datetime
from flask import current_app
import requests

from app import db
from app.models import Notification, Court, TimeSlot
from app.models.notification import NotificationType, NotificationStatus

class NotificationService:
    def __init__(self, app=None):
        self.app = app
        if app:
            self.init_app(app)
    
    def init_app(self, app):
        self.wechat_app_id = app.config.get('WECHAT_APP_ID', '')
        self.wechat_app_secret = app.config.get('WECHAT_APP_SECRET', '')
        self.wechat_template_id = app.config.get('WECHAT_TEMPLATE_ID', '')
        
        self.sms_access_key = app.config.get('SMS_ACCESS_KEY', '')
        self.sms_secret_key = app.config.get('SMS_SECRET_KEY', '')
        self.sms_sign_name = app.config.get('SMS_SIGN_NAME', '')
        self.sms_template_code = app.config.get('SMS_TEMPLATE_CODE', '')
    
    def send_booking_confirmation(self, booking):
        court = Court.query.get(booking.court_id)
        slot = TimeSlot.query.get(booking.slot_id)
        
        if not court or not slot:
            return False
        
        booking_datetime = datetime.combine(booking.booking_date, slot.start_time)
        
        message_data = {
            'court_name': court.name,
            'court_location': court.location,
            'booking_date': booking.booking_date.strftime('%Y-%m-%d'),
            'start_time': str(slot.start_time),
            'end_time': str(slot.end_time),
            'price': f'{booking.price:.2f}',
            'entry_code': booking.entry_code
        }
        
        from app.models import User
        user = User.query.get(booking.user_id)
        
        if user.wechat_openid:
            self._send_wechat_message(booking, user.wechat_openid, message_data)
        
        if user.phone:
            self._send_sms(booking, user.phone, message_data)
        
        return True
    
    def _send_wechat_message(self, booking, openid, message_data):
        notification = Notification(
            booking_id=booking.id,
            notification_type=NotificationType.WECHAT,
            status=NotificationStatus.PENDING,
            recipient=openid,
            content=json.dumps(message_data, ensure_ascii=False)
        )
        db.session.add(notification)
        db.session.commit()
        
        try:
            access_token = self._get_wechat_access_token()
            if not access_token:
                notification.status = NotificationStatus.FAILED
                notification.error_message = '无法获取微信access_token'
                db.session.commit()
                return False
            
            url = f'https://api.weixin.qq.com/cgi-bin/message/subscribe/send?access_token={access_token}'
            
            template_data = {
                'thing1': {'value': message_data['court_name'][:20]},
                'date2': {'value': f"{message_data['booking_date']} {message_data['start_time']}"},
                'thing3': {'value': message_data['court_location'][:20]},
                'character_string4': {'value': message_data['entry_code']},
                'amount5': {'value': message_data['price']}
            }
            
            payload = {
                'touser': openid,
                'template_id': self.wechat_template_id,
                'page': 'pages/booking/detail',
                'data': template_data
            }
            
            response = requests.post(url, json=payload, timeout=10)
            result = response.json()
            
            if result.get('errcode') == 0:
                notification.status = NotificationStatus.SENT
                notification.sent_at = datetime.utcnow()
            else:
                notification.status = NotificationStatus.FAILED
                notification.error_message = result.get('errmsg', '未知错误')
            
            db.session.commit()
            return result.get('errcode') == 0
            
        except Exception as e:
            notification.status = NotificationStatus.FAILED
            notification.error_message = str(e)
            db.session.commit()
            return False
    
    def _send_sms(self, booking, phone, message_data):
        notification = Notification(
            booking_id=booking.id,
            notification_type=NotificationType.SMS,
            status=NotificationStatus.PENDING,
            recipient=phone,
            content=json.dumps(message_data, ensure_ascii=False)
        )
        db.session.add(notification)
        db.session.commit()
        
        try:
            sms_content = (
                f"【球场预约】您的预约已确认！\n"
                f"场地：{message_data['court_name']}\n"
                f"时间：{message_data['booking_date']} {message_data['start_time']}-{message_data['end_time']}\n"
                f"地点：{message_data['court_location']}\n"
                f"入场码：{message_data['entry_code']}\n"
                f"金额：¥{message_data['price']}\n"
                f"请凭入场码准时入场。"
            )
            
            success = self._send_sms_via_provider(phone, sms_content, message_data)
            
            if success:
                notification.status = NotificationStatus.SENT
                notification.sent_at = datetime.utcnow()
            else:
                notification.status = NotificationStatus.FAILED
                notification.error_message = '短信发送失败'
            
            db.session.commit()
            return success
            
        except Exception as e:
            notification.status = NotificationStatus.FAILED
            notification.error_message = str(e)
            db.session.commit()
            return False
    
    def _get_wechat_access_token(self):
        if not self.wechat_app_id or not self.wechat_app_secret:
            return None
        
        url = (
            f'https://api.weixin.qq.com/cgi-bin/token'
            f'?grant_type=client_credential'
            f'&appid={self.wechat_app_id}'
            f'&secret={self.wechat_app_secret}'
        )
        
        try:
            response = requests.get(url, timeout=10)
            result = response.json()
            return result.get('access_token')
        except Exception:
            return None
    
    def _send_sms_via_provider(self, phone, content, message_data):
        if not self.sms_access_key or not self.sms_secret_key:
            current_app.logger.warning(f"SMS not configured. Would send to {phone}: {content}")
            return True
        
        return True
