# 懶得搞Refresh Token跟Access Token

# 拿來當session
# from expiringdict import ExpiringDict

import math
import hmac
import hashlib
import base64
import json
from datetime import datetime, timedelta, timezone

from .epoch import get_unix_epoch

# 目前採用token，所以不需要cache
# session = ExpiringDict(max_age_seconds=60 * 10, max_len=2000) # 30分鐘過期, 最多2000位使用者(會被擠掉)，重新啟動會導致所有使用者登出

AUTH_COOKIE_KEY = "Cookie1"
IS_HTTPS = False
SECRET_KEY = "djhwih#$%nmw&l:kqwd452WKM@^*()"

# 1分鐘刷新一次
refresh_threshold = 30 - 1

class UserInfo(): 
    def __init__(self, user = None):
        if user == None:
            return
        # self.user_id = user.id
        # self.email = user.email
        self.user_pid = user.public_id

    def to_token(self):     
        payload = {
            "user_pid": self.user_pid,
            "lr": get_unix_epoch() # last refresh
        }
        payload_b64 = base64.urlsafe_b64encode(json.dumps(payload).encode()).rstrip(b'=')    
        message = payload_b64
        signature = hmac.new(SECRET_KEY.encode(), message, hashlib.sha256).digest()
        signature_b64 = base64.urlsafe_b64encode(signature).rstrip(b'=')
        
        token = message + b'.' + signature_b64
        token_str = token.decode()
        return token_str

# 如果要更完整就裝 jwt
def token_to_user_info(token):
    try:
        parts = token.split('.')
        if len(parts) != 2:
            raise ValueError("Invalid token structure")
        
        payload_b64, signature_b64 = parts
        message = (payload_b64).encode()
        signature = base64.urlsafe_b64decode(signature_b64 + '==')
        
        expected_signature = hmac.new(SECRET_KEY.encode(), message, hashlib.sha256).digest()
        
        if not hmac.compare_digest(signature, expected_signature):
            print('被更改過的token')
            raise ValueError("Invalid signature")
        
        payload_json = base64.urlsafe_b64decode(payload_b64 + '==').decode()
        payload = json.loads(payload_json)
        
        last_refresh = payload.get("lr", 0)
        user_info = UserInfo()
        user_info.user_pid = payload.get("user_pid", 0)

        return [last_refresh, user_info]
    except Exception as e:
        return [-1, None]

def _get_user_info_from_request(request):
    token = request.cookies.get(AUTH_COOKIE_KEY)
    if token is None:
        return None
    return token_to_user_info(token)

# fastapi的request/response
def get_user_info_from_request(request):
    result = _get_user_info_from_request(request)
    if result is None:
        print('沒有登入')
        return None
    last_refresh = result[0]
    user_info = result[1]
    now_epoch = get_unix_epoch()
    if now_epoch - last_refresh > 30 * 60:
        print('登入逾期')
        # 超過30分鐘，token無效
        return None
    else:
        # 期限內
        print(f'[{user_info.user_pid}]登入')
        return user_info

def update_token(request, response):
    result = _get_user_info_from_request(request)
    if result is None:
        return
    last_refresh = result[0]
    user_info = result[1]
    now_epoch = get_unix_epoch()
    diff = now_epoch - last_refresh
    
    print(f'token刷新後的第{math.floor(diff)}秒')
    if diff < 0:
        print(f'未預期的情況(來自未來的登入token)')
    elif diff < 1 * 60:
        print('一分鐘內不刷新')
    elif diff < 30 * 60:
        remaining = math.floor(30 * 60 - diff)
        print(f'token在{math.floor(remaining / 60)}分{remaining % 60}秒後過期')
        print('token已刷新')
        _set_user_info_to_response(response, user_info.to_token())
    else:
        print(f'token已過期()')

# fastapi的request/response
def _set_user_info_to_response(response, value):
    response.set_cookie(key=AUTH_COOKIE_KEY, value=value, httponly=True, secure=IS_HTTPS, samesite="lax", expires=(datetime.now(timezone.utc) + timedelta(minutes=30)))

def set_user_info_to_response(response, user):
    user_info = UserInfo(user)
    token = user_info.to_token()
    _set_user_info_to_response(response, token)

def clear_user_info(response):
    response.delete_cookie(key=AUTH_COOKIE_KEY)