import smtplib
from email.mime.text import MIMEText
from email.header import Header
from contextlib import contextmanager

# 邮件服务器配置

@contextmanager
def _smtp_connection(host, port):
    smtpObj = smtplib.SMTP(host, port, timeout=8 * 1000)
    try:
        yield smtpObj
    finally:
        smtpObj.quit()

def send_mail(email, title, content, from_name, to_name, smtp_config):
    mail_host = smtp_config["mail_host"]
    mail_user = smtp_config["mail_user"]
    mail_pass = smtp_config["mail_pass"]
    
    # 设置邮件内容
    message = MIMEText(content, 'plain', 'utf-8')
    message['From'] = Header(from_name, 'utf-8')
    message['To'] = Header(to_name, 'utf-8')
    message['Subject'] = Header(title, 'utf-8')
    print('before send')
    with _smtp_connection("smtp.gmail.com", 587) as smtpObj:
        smtpObj = smtplib.SMTP(mail_host, 587)
        smtpObj.ehlo()            # 向服务器标识自身
        smtpObj.starttls()        # 启用 TLS 加密
        smtpObj.ehlo()            # 重新标识（某些服务器需要）
        smtpObj.login(mail_user, mail_pass)
        smtpObj.sendmail(mail_user, [email,], message.as_string())
        return True