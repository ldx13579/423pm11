from datetime import datetime
from threading import Lock
from flask import current_app

from app import db
from app.models import PriceConfig

_price_cache = {}
_price_cache_lock = Lock()
_price_cache_time = None

def _get_cache_key(court_type, day_of_week, slot_id):
    return f"{court_type}:{day_of_week}:{slot_id}"

def clear_price_cache():
    global _price_cache, _price_cache_time
    with _price_cache_lock:
        _price_cache.clear()
        _price_cache_time = None

def calculate_price(court, slot, booking_date, special_date=None):
    price = court.base_price
    court_type = court.court_type
    day_of_week = booking_date.weekday()
    slot_id = slot.id
    
    cache_ttl = current_app.config.get('PRICE_CACHE_TTL', 300)
    global _price_cache, _price_cache_time
    
    cache_key = _get_cache_key(court_type, day_of_week, slot_id)
    use_cache = True
    
    if use_cache:
        with _price_cache_lock:
            now = datetime.utcnow()
            if _price_cache_time and (now - _price_cache_time).total_seconds() < cache_ttl:
                if cache_key in _price_cache:
                    cached_price, cached_multiplier = _price_cache[cache_key]
                    price = cached_price
                    if special_date:
                        price *= special_date.price_multiplier
                    return round(price, 2)
    
    price_configs = PriceConfig.query.filter_by(
        court_type=court_type,
        is_active=True
    ).order_by(PriceConfig.priority.desc()).all()
    
    matched_price = price
    matched_multiplier = 1.0
    
    for config in price_configs:
        if config.day_of_week is not None and config.day_of_week != day_of_week:
            continue
        if config.slot_id is not None and config.slot_id != slot_id:
            continue
        
        if config.price:
            matched_price = config.price
        if config.price_multiplier:
            matched_multiplier = config.price_multiplier
        break
    
    price = matched_price * matched_multiplier
    
    if use_cache:
        with _price_cache_lock:
            _price_cache[cache_key] = (matched_price, matched_multiplier)
            _price_cache_time = datetime.utcnow()
    
    if special_date:
        price *= special_date.price_multiplier
    
    return round(price, 2)
