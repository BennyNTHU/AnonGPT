from .web_db import WebDatabase

import time
import random
import hmac
import hashlib
from ._send_mail import send_mail

from datetime import datetime, timedelta
from .epoch import get_unix_epoch
from .config import get_config
import uuid

# 1(使用pip)    :pip install argon2-cffi
# 2(使用conda)  :conda install -c conda-forge argon2-cffi
## from argon2 import PasswordHasher

ACTION_TYPE_SEND_OTP = 1

def get_otp_mail_context(otp): 
    return f'''重設密碼的6位驗證碼為:{otp}，
該驗證碼將於5分鐘後過期。
'''
class WebService:
    def __init__(self):
        self.config = get_config()
        ## self.ph = PasswordHasher()

    def _hash(self, text, salt):
        return hashlib.pbkdf2_hmac('sha256', text.encode('utf-8'), salt.encode('utf-8'), 100000).hex()

    # 建議是用argon2來用，確定要的話則安裝模組後移除有兩個#的註解
    def _hash_password(self, password, slat):
        return self._hash(password, slat)
        ## return self._hash(password)

    def _verify_password(self, hashed_password, password, slat):
        try:
            return hmac.compare_digest(self._hash_password(password, slat), hashed_password)
            ## return self.ph.verify(hashed_password, password)
        except:
            return False

    def add_user(self, email, password):
        try:
            with WebDatabase() as db:
                try_time = 1
                while try_time <= 3:
                    public_id = uuid.uuid4().hex
                    if db.get_user_by_public_id(public_id) is None:
                        break
                    else:
                        try_time += 1
                if try_time > 3:
                    raise "超過最大嘗試次數(生成public id)"
                hashed_password = self._hash_password(password, public_id)
                db.add_user(public_id, email, hashed_password)
                return [True, "成功新增使用者"]
        except Exception as ex:
            print(ex)
            return [False, "無法新增使用者"]
    
    def get_user_by_email(self, email):
        with WebDatabase() as db:
            return db.get_user_by_email(email)
        
    def get_user_by_public_id(self, pid):
        with WebDatabase() as db:
            return db.get_user_by_public_id(pid)

    def verify_user(self, email, password):
        with WebDatabase() as db:
            user = db.get_user_by_email(email)
            # 實在是懶得再用一個欄位存salt了
            if user is not None and self._verify_password(user.password, password, user.public_id):
                return user
            return None

    # 儘管這裡不會洩漏帳號是否存在，但是註冊會，除非註冊時要求驗證信箱
    def request_otp(self, email, ip_address):
        try:
            with WebDatabase() as db:
                timestamp_now = get_unix_epoch()
                print('查詢log')
                logs = db.get_action_logs(ip_address, timestamp_now - 86400, timestamp_now)

                # 一天一個IP不能超過100筆
                if len(logs) > 100:
                    return [False, "今天已經發送很多驗證碼了，請明天在試"]

                # 一小時內一個IP不能超過50筆
                if sum(1 for x in logs if (x.timestamp + 30 * 60 > timestamp_now)) > 50:
                    return [False, "發送的太頻繁了，請一小時後在試"]

                # 十分鐘內個IP不能超過10筆
                if sum(1 for x in logs if (x.timestamp + 10 * 60 > timestamp_now)) > 10:
                    return [False, "發送的太頻繁了，請十分鐘後在試"]


                print('查詢是否存在使用者')
                user = db.get_user_by_email(email)
                if user:
                    result = db.add_otp(user.id)
                    send_mail(email, "AnonGPT:", get_otp_mail_context(result[1]),"Anon bot", email, self.config["smtp"])
                    # return [True, ""]
                    db.add_action_log(ip_address, ACTION_TYPE_SEND_OTP, user.id)
                else: 
                    print(f'email({email}) not existed!')
                    # 停止一段隨機時長(second)
                    time.sleep((random.choice([1, 2, 2, 2, 3, 3, 3, 3, 3, 4, 7]) + random.random()))
                    db.add_action_log(ip_address, ACTION_TYPE_SEND_OTP)

            return [True, "已寄送otp至指定信箱"]
        except Exception as ex:
            print("發送otp:" + ex)
            return [False, "發生了意外狀況，請在試一次"]
    
    def reset_pw(self, email, new_password, one_time_password):
        try:
            print('try to send mail!')
            with WebDatabase() as db:
                user = db.get_user_by_email(email)
                if user == None:
                    return [False, "不存在的使用者"]

                otp = db.get_otp(user.id)

                if otp is None:
                    return [False, "過期或不存在的一次性密碼"]

                if otp.try_times >= 5:
                    return [False, "該密碼已達錯誤上限(5)，請重新發送密碼"]

                if otp.password != one_time_password:
                    print(f'預期密碼:{otp.password} 實際密碼: {one_time_password}')
                    db.otp_try_times_add_1(user.id)
                    return [False, "錯誤的密碼"]

                print('otp passed!')
                hashed_new_password = self._hash_password(new_password, user.public_id)
                db.reset_user_pw(user.id, hashed_new_password)
                print('reset success!')
                db.remove_and_clear_otp(user.id)
            return [True, "重置密碼成功"]
        except Exception as ex:
            print(ex)
            return [False, "發生了意外狀況，請在試一次"]
    