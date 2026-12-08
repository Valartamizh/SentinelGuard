"""Fill missing local settings. Existing credentials and database volumes are preserved."""
import base64
import secrets
from pathlib import Path


def initialize(path):
    content = path.read_text(encoding="utf-8-sig") if path.exists() else ""
    settings = dict(line.split("=", 1) for line in content.splitlines()
                    if "=" in line and not line.lstrip().startswith("#"))
    db = settings.get("POSTGRES_PASSWORD") or settings.get("DB_PASSWORD") or secrets.token_hex(32)
    defaults = {"POSTGRES_PASSWORD": db, "DB_PASSWORD": db, "ADMIN_USERNAME": "admin",
                "ADMIN_PASSWORD": secrets.token_hex(24), "AI_ENGINE_API_KEY": secrets.token_hex(32),
                "JWT_SECRET": base64.b64encode(secrets.token_bytes(48)).decode("ascii")}
    for name in settings.keys() & defaults.keys():
        if not settings[name] or settings[name].startswith("<"):
            raise ValueError(f"Set a real value for {name} in .env")
    if settings.get("DB_PASSWORD", db) != settings.get("POSTGRES_PASSWORD", db):
        raise ValueError("DB_PASSWORD and POSTGRES_PASSWORD must match")
    missing = [f"{key}={value}" for key, value in defaults.items() if key not in settings]
    if missing:
        with path.open("a", encoding="utf-8") as stream:
            if content and not content.endswith("\n"):
                stream.write("\n")
            stream.write("\n".join(missing) + "\n")


if __name__ == "__main__":
    initialize(Path(__file__).resolve().with_name(".env"))
    print("Local settings ready in .env")
