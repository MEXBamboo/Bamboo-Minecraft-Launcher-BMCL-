import hashlib
import uuid
from pathlib import Path

def generate_offline_uuid(username: str) -> str:
    s = f"OfflinePlayer:{username}"
    md5 = hashlib.md5(s.encode('utf-8')).digest()
    md5 = bytearray(md5)
    md5[6] = (md5[6] & 0x0f) | 0x30
    md5[8] = (md5[8] & 0x3f) | 0x80
    return str(uuid.UUID(bytes=bytes(md5)))

def ensure_dir(p: Path):
    p.mkdir(parents=True, exist_ok=True)