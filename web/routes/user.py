from fastapi import APIRouter, Request, Response
from fastapi.responses import RedirectResponse
from typing import Dict
from .._session import  get_user_info_from_request, set_user_info_to_response, clear_user_info
from pydantic import BaseModel
from ..web_service import WebService

router = APIRouter()
ERROR_CODE_LOGIN_FAILED = "帳號或密碼錯誤"
ERROR_CODE_REGISTER_FAILED = "無法註冊"

# Api request model(需要完全符合，可多不可少)
class ResetRequestModel(BaseModel): 
    email: str

class ResetPWModel(BaseModel): 
    email: str
    new_password: str
    otp: str

class LoginPWModel(BaseModel): 
    email: str
    password: str

class RegisterPWModel(BaseModel): 
    email: str
    password: str

# 發送otp至mail
@router.post("/api/password-reset/request")
async def reset_pw_request(request: Request, model: ResetRequestModel):
    web_service = WebService()
    ip = request.client # 如沒有處理反向代理，設定--proxy-headers
    result = web_service.request_otp(model.email, ip.host)
    return {
        "status": result[0],
        "message": result[1]
    }

# 重設密碼
@router.post("/api/password-reset/reset")
async def reset_password(request: Request, model: ResetPWModel):
    web_service = WebService()
    result = web_service.reset_pw(model.email, model.new_password, model.otp)
    return {
        "status": result[0],
        "message": result[1]
    }

@router.post("/api/login")
async def login(request: Request, response: Response, model: LoginPWModel):
    web_service = WebService()
    user = web_service.verify_user(model.email, model.password)
    print(f'登入:{model.email};{model.password}({user is not None})')
    if user:
        set_user_info_to_response(response, user)
        return {
            "status": True,
            "message": ""
        }
    else:
        return {
            "status": False,
            "message": "帳號或密碼錯誤"
        }

@router.get("/api/logout")
async def logout(request: Request):
    res = RedirectResponse(url="/login/")
    clear_user_info(res)
    return res

# Form body
@router.post("/api/register")
async def register(model: RegisterPWModel):
    web_service = WebService()
    result = web_service.add_user(model.email, model.password)
    return {
        "status": result[0],
        "message": result[1]
    }
