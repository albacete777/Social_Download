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


def request_system_action(session, action: str) -> bool:
    """Atomically queue one deferred operation; main consumes it between downloads."""
    existing = session.get(ApplicationSetting, "system_action")
    if existing is not None and existing.value:
        return False
    if existing is None:
        existing = ApplicationSetting(key="system_action", value=action)
        session.add(existing)
    else:
        existing.value = action
    session.commit()
    return True


def consume_system_action(session) -> str | None:
    setting = session.get(ApplicationSetting, "system_action")
    if setting is None or not setting.value:
        return None
    action = setting.value
    setting.value = ""
    session.commit()
    return action
