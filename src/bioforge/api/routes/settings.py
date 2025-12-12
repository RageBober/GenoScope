"""User settings routes (stub implementation)."""

from pydantic import BaseModel

from fastapi import APIRouter

from bioforge.api.deps import CurrentActiveUser


router = APIRouter(prefix="/settings", tags=["settings"])


class UserSettings(BaseModel):
    """User settings schema."""

    notifications: dict = {}
    preferences: dict = {}
    theme: str = "light"
    language: str = "en"


class NotificationSettings(BaseModel):
    """Notification settings schema."""

    email_on_job_complete: bool = True
    email_on_job_failed: bool = True
    browser_notifications: bool = False


class IntegrationSettings(BaseModel):
    """Integration settings schema."""

    name: str
    enabled: bool = False
    config: dict = {}


@router.get("", response_model=UserSettings)
async def get_settings(
    user: CurrentActiveUser,
) -> UserSettings:
    """
    Get user settings.

    Note: This is a stub implementation. Settings are not persisted yet.
    """
    return UserSettings(
        notifications={
            "email_on_job_complete": True,
            "email_on_job_failed": True,
            "browser_notifications": False,
        },
        preferences={
            "default_reference_genome": "GRCh38",
            "auto_start_jobs": False,
        },
        theme="light",
        language="en",
    )


@router.put("", response_model=UserSettings)
async def update_settings(
    data: UserSettings,
    user: CurrentActiveUser,
) -> UserSettings:
    """
    Update user settings.

    Note: This is a stub implementation. Changes are not persisted.
    """
    # TODO: Implement settings persistence
    return data


@router.get("/notifications", response_model=NotificationSettings)
async def get_notification_settings(
    user: CurrentActiveUser,
) -> NotificationSettings:
    """Get notification settings."""
    return NotificationSettings()


@router.put("/notifications", response_model=NotificationSettings)
async def update_notification_settings(
    data: NotificationSettings,
    user: CurrentActiveUser,
) -> NotificationSettings:
    """Update notification settings."""
    # TODO: Implement persistence
    return data


@router.get("/integrations")
async def list_integrations(
    user: CurrentActiveUser,
) -> list[IntegrationSettings]:
    """List available integrations."""
    return [
        IntegrationSettings(name="s3", enabled=False, config={}),
        IntegrationSettings(name="slack", enabled=False, config={}),
        IntegrationSettings(name="email", enabled=True, config={}),
    ]


@router.put("/integrations/{integration}")
async def configure_integration(
    integration: str,
    config: dict,
    user: CurrentActiveUser,
) -> IntegrationSettings:
    """Configure an integration."""
    # TODO: Implement integration configuration
    return IntegrationSettings(name=integration, enabled=True, config=config)
