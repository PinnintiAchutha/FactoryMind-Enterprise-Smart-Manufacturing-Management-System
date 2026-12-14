"""Authentication, RBAC, AuditLog, and SystemConfig schemas."""

from datetime import datetime
from typing import Dict, List, Optional

from pydantic import BaseModel, EmailStr, Field

from app.schemas.common import ORMBaseModel


class PermissionOut(ORMBaseModel):
    id: int
    code: str
    module: str
    description: str


class RoleOut(ORMBaseModel):
    id: int
    name: str
    display_name: str
    description: str
    is_system: bool
    permissions: List[PermissionOut] = []


class RoleUpdatePermissions(BaseModel):
    permission_codes: List[str]


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    role_id: int
    factory_id: Optional[int] = None
    is_active: bool = True


class UserUpdate(BaseModel):
    email: Optional[EmailStr] = None
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    role_id: Optional[int] = None
    factory_id: Optional[int] = None
    is_active: Optional[bool] = None
    password: Optional[str] = Field(default=None, min_length=8, max_length=128)


class UserOut(ORMBaseModel):
    id: int
    username: str
    email: str
    full_name: str
    is_active: bool
    role_id: int
    factory_id: Optional[int] = None
    last_login_at: Optional[datetime] = None
    created_at: datetime
    role_name: Optional[str] = None
    role_display_name: Optional[str] = None
    permissions: List[str] = []


class LoginRequest(BaseModel):
    username: str
    password: str


class RegisterRequest(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    factory_id: Optional[int] = None


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserOut


class RefreshTokenRequest(BaseModel):
    refresh_token: str


class PasswordChangeRequest(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)


class AuditLogOut(ORMBaseModel):
    id: int
    user_id: Optional[int] = None
    username: str
    action: str
    entity_type: str
    entity_id: Optional[str] = None
    details: Optional[Dict] = None
    ip_address: Optional[str] = None
    created_at: datetime


class SystemConfigOut(ORMBaseModel):
    id: int
    key: str
    value: str
    category: str
    description: str
    is_editable: bool
    updated_at: datetime


class SystemConfigUpdate(BaseModel):
    value: str
    description: Optional[str] = None
