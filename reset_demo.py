"""Run from the IFM22 folder with the server stopped. Keeps all IFM records."""
from pathlib import Path
from secrets import token_bytes, token_urlsafe
from database import DB, digest, transaction


def reset():
    destination = Path(DB).parent / "accounts.txt"
    if not Path(DB).is_file():
        raise SystemExit("Cannot find the existing campus database.")
    with transaction() as db:
        names = [row[0] for row in db.execute("SELECT name FROM users ORDER BY name")]
        if sorted(names) != sorted(["admin","student","staff","supervisor","tech","tech2"]):
            raise SystemExit("Expected six IFM demo users. No accounts changed.")
        credentials = []
        for name in names:
            salt, password = token_bytes(16), token_urlsafe(16)
            db.execute("UPDATE users SET salt=?,hash=? WHERE name=?",
                       (salt,digest(password,salt),name))
            credentials.append(f"{name}  {password}")
        db.execute("DELETE FROM sessions")
        destination.write_text("\n".join(credentials),encoding="utf-8")
        destination.chmod(0o600)
    print("Six demo passwords updated in accounts.txt. All sessions signed out.")


if __name__ == "__main__":
    reset()
