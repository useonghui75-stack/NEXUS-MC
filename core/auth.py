import hashlib
import uuid


def offline_uuid(username: str) -> str:
    raw = f"OfflinePlayer:{username}".encode("utf-8")
    digest = hashlib.md5(raw).digest()
    b = bytearray(digest)
    b[6] = (b[6] & 0x0F) | 0x30
    b[8] = (b[8] & 0x3F) | 0x80
    return str(uuid.UUID(bytes=bytes(b)))


def build_offline_auth(username: str) -> dict[str, str]:
    clean_name = username.strip() or "Player"
    return {
        "auth_player_name": clean_name,
        "auth_uuid": offline_uuid(clean_name),
        "auth_access_token": "00000000000000000000000000000000",
        "user_type": "legacy",
        "user_properties": "{}",
    }
