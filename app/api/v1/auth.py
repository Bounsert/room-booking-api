from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.security import OAuth2PasswordRequestForm

from app.api.deps import CurrentUser, DbSession, rate_limit
from app.schemas.user import RefreshRequest, Token, UserCreate, UserRead
from app.services import auth as auth_service
from app.services import tokens as token_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=UserRead,
    status_code=201,
    dependencies=[Depends(rate_limit("register", 5, 60))],
)
def register(data: UserCreate, db: DbSession):
    return auth_service.register_user(db, data)


@router.post(
    "/login",
    response_model=Token,
    dependencies=[Depends(rate_limit("login", 10, 60))],
)
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: DbSession):
    user = auth_service.authenticate(db, form.username, form.password)
    return token_service.create_token_pair(db, user.id)


@router.post(
    "/refresh",
    response_model=Token,
    dependencies=[Depends(rate_limit("refresh", 30, 60))],
)
def refresh(data: RefreshRequest, db: DbSession):
    return token_service.rotate_refresh_token(db, data.refresh_token)


@router.post("/logout", status_code=204)
def logout(data: RefreshRequest, db: DbSession) -> None:
    token_service.revoke_refresh_token(db, data.refresh_token)


@router.get("/me", response_model=UserRead)
def me(user: CurrentUser):
    return user
