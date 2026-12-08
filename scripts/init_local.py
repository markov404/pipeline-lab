"""Generate an individual JCR key outside version control, without overwriting it."""
import secrets
from pathlib import Path


if __name__ == "__main__":
    directory = Path(__file__).resolve().parents[1] / ".local"
    directory.mkdir(exist_ok=True)
    key = directory / "master.key"
    if not key.exists():
        key.write_text(secrets.token_hex(32) + "\n", encoding="ascii")
        print("Created .local/master.key (ignored by Git).")
    else:
        print("Existing local key preserved.")
