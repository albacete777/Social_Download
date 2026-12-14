import json

from sqlalchemy import update
from sqlalchemy.exc import IntegrityError

from ..database.models import ApplicationSetting


def get_runtime_value(session, key: str, default: str | None = None) -> str | None:
    setting = session.get(ApplicationSetting, key)
    return setting.value if setting is not None else default


def set_runtime_value(session, key: str, value: str) -> None:
    setting = session.get(ApplicationSetting, key)
    if setting is None:
        setting = ApplicationSetting(key=key, value=str(value))
        session.add(setting)
    else:
        setting.value = str(value)
    session.commit()


def request_system_action(
    session, action: str, actor_id: str | None = None, actor_name: str | None = None
) -> bool:
    """Atomically queue one deferred operation with its requesting Discord identity."""
    if action not in {"pause_10m", "restart", "update"}:
        return False
    payload = json.dumps({
        "action": action,
        "actor_id": str(actor_id or "unknown"),
        "actor_name": str(actor_name or "Discord user"),
    }, ensure_ascii=False)
    existing = session.get(ApplicationSetting, "system_action")
    if existing is None:
        session.add(ApplicationSetting(key="system_action", value=payload))
        try:
            session.commit()
            return True
        except IntegrityError:
            session.rollback()
            return False

    result = session.execute(
        update(ApplicationSetting)
        .where(ApplicationSetting.key == "system_action", ApplicationSetting.value == "")
        .values(value=payload)
    )
    session.commit()
    return result.rowcount == 1


def consume_system_action_details(session) -> dict | None:
    setting = session.get(ApplicationSetting, "system_action")
    if setting is None or not setting.value:
        return None
    raw = setting.value
    setting.value = ""
    session.commit()
    try:
        payload = json.loads(raw)
        if isinstance(payload, dict) and payload.get("action"):
            return payload
    except (TypeError, ValueError):
        pass
    # Compatibility with a plain action value written by an older development build.
    return {"action": raw, "actor_id": "system", "actor_name": "system"}


def consume_system_action(session) -> str | None:
    details = consume_system_action_details(session)
    return details.get("action") if details else None
