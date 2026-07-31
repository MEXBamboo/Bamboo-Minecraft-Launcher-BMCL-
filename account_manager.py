import json
import uuid
from pathlib import Path
import utils
import config

class AccountManager:
    def __init__(self):
        self.accounts_file = config.BASE_DIR / "accounts.json"
        self.load()

    def load(self):
        self.accounts = []
        if self.accounts_file.exists():
            try:
                self.accounts = json.loads(self.accounts_file.read_text())
            except:
                pass

    def save(self):
        self.accounts_file.write_text(json.dumps(self.accounts, indent=2))

    def add_offline(self, username: str):
        uid = utils.generate_offline_uuid(username)
        acc = {
            "type": "offline",
            "username": username,
            "uuid": uid,
            "token": "0",
            "id": str(uuid.uuid4())
        }
        self.accounts.append(acc)
        self.save()
        return acc

    def get_all(self):
        return [{"id": a["id"], "type": a["type"], "username": a["username"], "uuid": a["uuid"]} for a in self.accounts]

    def get_by_id(self, aid):
        for a in self.accounts:
            if a["id"] == aid:
                return a
        return None