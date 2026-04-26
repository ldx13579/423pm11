from datetime import datetime, date, timedelta
from app import db

class MemberLevel:
    BRONZE = 'bronze'
    SILVER = 'silver'
    GOLD = 'gold'
    PLATINUM = 'platinum'
    DIAMOND = 'diamond'

MEMBER_LEVEL_CONFIG = {
    MemberLevel.BRONZE: {'min_points': 0, 'discount_rate': 1.0, 'name': '普通会员'},
    MemberLevel.SILVER: {'min_points': 1000, 'discount_rate': 0.95, 'name': '银卡会员'},
    MemberLevel.GOLD: {'min_points': 5000, 'discount_rate': 0.9, 'name': '金卡会员'},
    MemberLevel.PLATINUM: {'min_points': 20000, 'discount_rate': 0.85, 'name': '白金会员'},
    MemberLevel.DIAMOND: {'min_points': 50000, 'discount_rate': 0.8, 'name': '钻石会员'},
}

POINTS_EARN_RATE = 10

def get_member_level(total_points):
    levels = sorted(MEMBER_LEVEL_CONFIG.items(), key=lambda x: x[1]['min_points'], reverse=True)
    for level_code, config in levels:
        if total_points >= config['min_points']:
            return level_code, config
    return MemberLevel.BRONZE, MEMBER_LEVEL_CONFIG[MemberLevel.BRONZE]

def calculate_earned_points(amount_spent):
    return int(amount_spent * POINTS_EARN_RATE)
