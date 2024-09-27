from fastapi import FastAPI, Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from datetime import datetime, timedelta
from ._session import update_token

app = FastAPI()

# Middleware 用來自動刷新 cookie
class CookieRefreshMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        if request.url.path == "/":
            update_token(request, response)

        return response
