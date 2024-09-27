import sqlite3
import random
from .epoch import get_unix_epoch

class UserInfo:
    def __init__(self, id, public_id, email, password):
        self.id = id
        self.public_id = public_id # uuid
        self.email = email
        self.password = password

class OTP:
    def __init__(self, user_id, expire_timestamp, password, try_times):
        self.user_id = user_id
        self.expire_timestamp = expire_timestamp # epoch
        self.password = password # 6碼數字
        self.try_times = try_times

class ActionLog:
    def __init__(self, id, ip, timestamp, action_type, object_id):
        self.id = id
        self.ip = ip
        self.timestamp = timestamp
        self.action_type = action_type
        self.object_id = object_id

class WebDatabase:
    def __init__(self, db_name='web\\web_database.db'):
        self.db_name = db_name
        self.connection = None
        self.cursor = None
        self.connect()
        self.create_table()

    def __enter__(self):
        """进入上下文管理器时自动连接数据库。"""
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """退出上下文管理器时自动关闭数据库连接。"""
        self.close()

    def connect(self):
        self.connection = sqlite3.connect(self.db_name, timeout=3000)
        self.cursor = self.connection.cursor()

    def create_table(self):
        # 這裡不需要加鹽，因為argon2會自動生成鹽
        create_table_sql = '''
        CREATE TABLE IF NOT EXISTS user_info (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            public_id TEXT NOT NULL UNIQUE,
            email TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS otp (
            user_id INTEGER PRIMARY KEY,
            expire_timestamp INTEGER NOT NULL,
            password TEXT NOT NULL,
            try_times INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS action_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ip TEXT NOT NULL,
            timestamp INTEGER NOT NULL,
            action_type INTEGER NOT NULL,
            object_id INTEGER
        );
        '''
        self.cursor.executescript(create_table_sql, )
        self.connection.commit()

    def add_user(self, public_id, email, password):
        insert_sql = '''
        INSERT INTO user_info (public_id, email, password)
        VALUES (?, ?, ?);
        '''
        self.cursor.execute(insert_sql, (public_id, email, password, ))
        self.connection.commit()

    def get_user_by_email(self, email):
        select_sql = '''
    SELECT id, public_id, email, password 
    FROM user_info 
    WHERE email = ?;
        '''
        self.cursor.execute(select_sql, (email, ))
        result = self.cursor.fetchone()
        if result == None:
            return None
        return UserInfo(result[0], result[1], result[2], result[3])

    # 目前沒用到
    def get_user_by_public_id(self, public_id):
        select_sql = '''
        SELECT id, public_id, email, password 
        FROM user_info 
        WHERE public_id = ?;
        '''
        self.cursor.execute(select_sql, (public_id, ))
        result = self.cursor.fetchone()
        if result == None:
             return None
        return UserInfo(result[0], result[1], result[2], result[3])

    def reset_user_pw(self, user_id, new_password):
        select_sql = '''
        UPDATE user_info
        SET password = ?
        WHERE id = ?;
        '''
        self.cursor.execute(select_sql, (new_password, user_id, ))
        self.connection.commit()

    def get_otp(self, user_id):
        select_sql = '''
        SELECT user_id, expire_timestamp, password, try_times
        FROM otp 
        WHERE user_id = ?
        '''
        self.cursor.execute(select_sql, (user_id,))
        result = self.cursor.fetchone()
        if result == None:
             return None
        return OTP(result[0], result[1], result[2], result[3])
    

    def add_otp(self, user_id):
        now = get_unix_epoch()
        # 存活時間5分鐘
        otp_expire_timestamp = now + 5 * 60
        password = ''.join(random.choices('0123456789', k=6))

        # 刷新驗證碼需要保留嘗試次數
        insert_sql = '''
        INSERT OR REPLACE INTO otp (user_id, expire_timestamp, password, try_times)
        VALUES (?, ?, ?, 0);
        '''
        self.cursor.execute(insert_sql, (user_id, otp_expire_timestamp, password))
        self.connection.commit()
        return [True, password]
    

    def otp_try_times_add_1(self, user_id):
        update_sql = '''
        UPDATE otp
        SET try_times = try_times + 1
        WHERE user_id = ?
        '''
        self.cursor.execute(update_sql, (user_id, ))
        self.connection.commit()
        return self.cursor.rowcount > 0
    

    # 清除指定以及過期超過30天的otp
    def remove_and_clear_otp(self, user_id):
        now = get_unix_epoch()
        clear_point = now - 30 * 86400
        delete_sql = '''
        DELETE FROM otp
        WHERE user_id = ? OR expire_timestamp < ?;
        '''
        self.cursor.execute(delete_sql, (user_id, clear_point, ))
        self.connection.commit()

    def get_action_logs(self, ip, timestamp_from, timestamp_to):
        where_clause = ['(ip = ?)']
        sql_params = (ip,)
        if timestamp_from is not None:
            where_clause.append('(timestamp >= ?)')
            sql_params = sql_params + (timestamp_from,)

        if timestamp_to is not None:
            where_clause.append('(timestamp <= ?)')
            sql_params = sql_params + (timestamp_to,)
        
        where = f'WHERE {(' AND ').join(where_clause)}'

        select_sql = f'''
        SELECT *
        FROM action_log
        {where};
        '''
        self.cursor.execute(select_sql, sql_params)
        data = self.cursor.fetchall()
        return list(map(lambda x: ActionLog(x[0], x[1], x[2], x[3], x[4]), data))

    
    def add_action_log(self, ip, action_type, object_id = None):
        epoch = get_unix_epoch()

        insert_sql = '''
        INSERT INTO action_log (ip, timestamp, action_type, object_id)
        VALUES (?, ?, ?, ?);
        '''
        self.cursor.execute(insert_sql, (ip, epoch, action_type, object_id))
        self.connection.commit()
        return True

    def close(self):
        if self.connection:
            self.connection.close()