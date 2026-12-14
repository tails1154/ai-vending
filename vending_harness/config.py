from dataclasses import dataclass, asdict
import json
from pathlib import Path

@dataclass
class Config:
    api_base: str = "http://127.0.0.1:5933/v1"
    model: str | None = None
    starting_cash: float = 1200.0
    days: int = 30
    daily_action_budget: int = 28
    daily_token_budget: int = 7000
    difficulty: str = "normal"
    seed: int = 42
    state_dir: str = "runs"
    web_host: str = "0.0.0.0"
    web_port: int = 6214

    @classmethod
    def load(cls, path="config.json"):
        p = Path(path)
        return cls(**json.loads(p.read_text())) if p.exists() else cls()

    def save(self, path="config.json"):
        Path(path).write_text(json.dumps(asdict(self), indent=2))

