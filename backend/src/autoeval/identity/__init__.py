"""Identity domain: OAuth users, one-time authorize states and server-side sessions."""

import logging
from datetime import UTC, datetime

from sqlalchemy import delete, func, select

from autoeval.identity.models import OAuthState, PlatformUser, UserSession
from autoeval.identity.routes import router

logger = logging.getLogger("autoeval.identity")

__all__ = [
    "cleanup_expired_identity_rows",
    "ensure_superadmin_bootstrap",
    "router",
    "superadmin_bootstrap_error",
]


def superadmin_bootstrap_error(
    *, environment: str, superadmin_accounts: list[str], valid_superadmin_count: int
) -> str | None:
    """生产环境必须存在产生超管的路径：库内有效超管或超管引导白名单。

    仅配置 AE_ADMIN_ACCOUNTS 的首次部署里，管理员没有授予角色的权限，
    所有账号都无法在管理界面指定首位超管，因此在启动阶段失败关闭。
    已有有效超管的升级部署不受影响。
    """
    if environment != "production":
        return None
    if superadmin_accounts or valid_superadmin_count:
        return None
    return (
        "Production requires a superadmin bootstrap (AE_SUPERADMIN_ACCOUNTS) "
        "or an existing valid superadmin; admin-only bootstrap cannot create "
        "the first superadmin"
    )


async def ensure_superadmin_bootstrap(sessions, settings) -> None:
    """生产启动校验：缺少任何超管来源时拒绝启动，避免部署成无超管的平台。"""
    if settings.environment != "production" or settings.superadmin_accounts:
        return
    async with sessions() as session:
        count = (
            await session.scalar(
                select(func.count())
                .select_from(PlatformUser)
                .where(
                    PlatformUser.role == "superadmin",
                    PlatformUser.suspended_at.is_(None),
                )
            )
        ) or 0
    message = superadmin_bootstrap_error(
        environment=settings.environment,
        superadmin_accounts=settings.superadmin_accounts,
        valid_superadmin_count=count,
    )
    if message is not None:
        raise RuntimeError(message)


async def cleanup_expired_identity_rows(sessions) -> None:
    """Delete expired one-time OAuth states and expired server-side sessions.

    被放弃或过期的登录 state、以及到期未登出的会话行会持续累积；
    由 API 生命周期在启动时执行一次并周期调用，保持两表规模受控。
    任何数据库异常只记日志（尽力而为），不拖垮应用启动与运行。
    """
    now = datetime.now(UTC)
    try:
        async with sessions() as session:
            await session.execute(delete(OAuthState).where(OAuthState.expires_at < now))
            await session.execute(delete(UserSession).where(UserSession.expires_at < now))
            await session.commit()
    except Exception:  # 尽力而为：连接失败可能是 OSError/TimeoutError，与配置叠加策略一致
        logger.warning("identity cleanup failed", exc_info=True)
