"""Phase 5 — Auth Router"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import create_access_token, hash_password, verify_password
from ..models.database import User, get_db
from ..models.schemas import Token, UserCreate

router = APIRouter(prefix="/api/auth", tags=["Auth"])


@router.post("/token", response_model=Token)
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),  # 接收 form 格式的帳密
    db: AsyncSession = Depends(get_db),
):
    """使用者登入，回傳 JWT Access Token。

    使用 OAuth2 Password Flow（表單格式）：
        username: 使用者名稱
        password: 明文密碼

    回傳：
        access_token: JWT 字串
        token_type:   "bearer"
    """
    # 查詢資料庫中是否有此使用者
    result = await db.execute(select(User).where(User.username == form_data.username))
    user = result.scalar_one_or_none()

    # 使用者不存在或密碼錯誤時，回傳相同的錯誤訊息（防止帳號枚舉攻擊）
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用戶名或密碼錯誤",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # 將 username 與 role 編碼進 JWT Payload
    token = create_access_token({"sub": user.username, "role": user.role})
    return Token(access_token=token)


@router.post("/register", response_model=dict, status_code=201)
async def register(
    user_in: UserCreate,
    db: AsyncSession = Depends(get_db),
):
    """註冊新使用者。

    角色說明：
        viewer: 只能查詢問答
        editor: 可上傳文件 + 查詢問答
        admin:  完整權限

    注意：目前任何人都能呼叫此端點，正式部署前應加上管理員驗證。
    """
    # 檢查使用者名稱是否已被使用
    result = await db.execute(select(User).where(User.username == user_in.username))
    if result.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="用戶名已存在")

    # 密碼使用 bcrypt 雜湊儲存（不儲存明文）
    user = User(
        username=user_in.username,
        hashed_password=hash_password(user_in.password),
        role=user_in.role,
    )
    db.add(user)
    await db.commit()
    return {"message": f"用戶 {user_in.username} 建立成功", "role": user_in.role}
