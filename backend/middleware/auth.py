import os
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt, JWTError

JWT_SECRET = os.getenv("JWT_SECRET", "vqa_label_secret_key_2024")
security = HTTPBearer()


def create_token(user_id, username, role):
    payload = {"id": user_id, "username": username, "role": role}
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


def verify_token(token):
    return jwt.decode(token, JWT_SECRET, algorithms=["HS256"])


def authenticate_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    try:
        payload = verify_token(credentials.credentials)
        return payload
    except JWTError:
        raise HTTPException(status_code=401, detail="令牌无效或已过期")
