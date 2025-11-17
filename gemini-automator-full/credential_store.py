import os, json, base64
from pathlib import Path
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.backends import default_backend
from cryptography.fernet import Fernet
import getpass

STORE_DIR = Path.home() / ".config" / "gemini-automator"
STORE_DIR.mkdir(parents=True, exist_ok=True)
STORE_FILE = STORE_DIR / "credentials.json"

def _derive_key(passphrase: str, salt: bytes) -> bytes:
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=480000,
        backend=default_backend()
    )
    return base64.urlsafe_b64encode(kdf.derive(passphrase.encode()))

def init_store_interactive():
    # Creates the credential store and stores an encrypted API key.
    print("Setting up Gemini Automator credential store.")
    api_key = getpass.getpass("Enter your Gemini API key (input hidden): ").strip()
    if not api_key:
        raise ValueError("API key required.")
    passphrase = getpass.getpass("Choose a passphrase to protect the key: ").strip()
    passphrase2 = getpass.getpass("Confirm passphrase: ").strip()
    if passphrase != passphrase2:
        raise ValueError("Passphrases did not match.")
    salt = os.urandom(16)
    key = _derive_key(passphrase, salt)
    f = Fernet(key)
    token = f.encrypt(api_key.encode())
    payload = {
        "salt": base64.b64encode(salt).decode(),
        "token": token.decode()
    }
    with open(STORE_FILE, "w") as fh:
        json.dump(payload, fh)
    print(f"Stored encrypted API key at {STORE_FILE}")

def get_api_key_interactive():
    # Ask for passphrase and decrypt
    if not STORE_FILE.exists():
        raise FileNotFoundError("Credential store not found. Run init_store_interactive() first.")
    import base64, getpass
    with open(STORE_FILE, "r") as fh:
        payload = json.load(fh)
    salt = base64.b64decode(payload["salt"])
    token = payload["token"].encode()
    passphrase = getpass.getpass("Enter passphrase to unlock API key: ")
    key = _derive_key(passphrase, salt)
    f = Fernet(key)
    api_key = f.decrypt(token).decode()
    return api_key

def get_api_key_nonblocking(passphrase: str):
    # Programmatic unlock (for GUI supplying passphrase)
    import base64
    if not STORE_FILE.exists():
        raise FileNotFoundError("Credential store not found.")
    with open(STORE_FILE, "r") as fh:
        payload = json.load(fh)
    salt = base64.b64decode(payload["salt"])
    token = payload["token"].encode()
    key = _derive_key(passphrase, salt)
    f = Fernet(key)
    api_key = f.decrypt(token).decode()
    return api_key
