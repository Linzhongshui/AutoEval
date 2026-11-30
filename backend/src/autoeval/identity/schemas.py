"""OAuth 会话与管理接口的公开响应。"""

from typing import Literal

from pydantic import BaseModel


class AuthResponse[T](BaseModel):
    data: T


class ProviderOption(BaseModel):
    provider: str
    display_name: str


class CurrentUserView(BaseModel):
    id: str
    provider: str
    login: str
    display_name: str
    email: str | None
    avatar_url: str | None
    role: Literal["superadmin", "admin", "regular"]


class AdminUserView(CurrentUserView):
    suspended_at: str | None
    created_at: str | None


class AdminConfigView(BaseModel):
    enforce_task_budget: bool
    evaluation_follow_up_enabled: bool
    langfuse_browser_url: str | None
    langfuse_host: str | None
    langfuse_project_id: str | None
    billing_execution_config: str | None


class LogoutResult(BaseModel):
    ok: bool
