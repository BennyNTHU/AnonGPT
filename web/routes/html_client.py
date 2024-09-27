from fastapi import APIRouter
from fastapi.responses import RedirectResponse

router = APIRouter()

@router.get("/login/")
def login_page():
    print('login page')
    return RedirectResponse("/media/pages/login.html")

@router.get("/register/")
def register_page():
    print('register page')
    return RedirectResponse("/media/pages/register.html")

@router.get("/reset_pw/")
def reset_pw_page():
    print('reset_pw page')
    return RedirectResponse("/media/pages/reset_pw.html")