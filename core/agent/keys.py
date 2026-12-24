"""API keys live in the operating-system keychain (macOS Keychain, Windows Credential Manager, Secret Service).
When no keychain is available the key is kept in memory for this session only, never written to a file."""

SERVICE = "SpectraFind assistant"
_memory = {}


def _kr():
    try:
        import keyring
        keyring.get_keyring()
        return keyring
    except Exception:                                    # noqa: BLE001
        return None


def get(provider):
    kr = _kr()
    if kr is not None:
        try:
            v = kr.get_password(SERVICE, provider)
            if v:
                return v
        except Exception:                                # noqa: BLE001
            pass
    return _memory.get(provider)


def put(provider, key, remember=True):
    """Store the key; returns 'keychain' or 'session'."""
    _memory[provider] = key
    kr = _kr()
    if remember and kr is not None:
        try:
            kr.set_password(SERVICE, provider, key)
            return "keychain"
        except Exception:                                # noqa: BLE001
            pass
    return "session"


def forget(provider):
    _memory.pop(provider, None)
    kr = _kr()
    if kr is not None:
        try:
            kr.delete_password(SERVICE, provider)
        except Exception:                                # noqa: BLE001
            pass
