import re
from dataclasses import dataclass, field

PLAYERS_RE = re.compile(r"^(\d+)\s*(?:-\s*(\d+))?$")
PLAYTIME_RE = re.compile(r"^(\d+)\s*(?:min)?$", re.IGNORECASE)


@dataclass
class RawRecord:
    line: int
    fields: dict[str, str] = field(default_factory=dict)
    error: str | None = None


def read_records(text: str) -> list[RawRecord]:
    records: list[RawRecord] = []
    current: RawRecord | None = None
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line:
            current = None
            continue
        if line.startswith("#"):
            continue
        if current is None:
            current = RawRecord(line=number)
            records.append(current)
        if ":" not in line:
            current.error = current.error or f"line {number} is not 'key: value'"
            continue
        key, value = line.split(":", 1)
        current.fields[key.strip().lower()] = value.strip()
    return records


def _require(fields: dict[str, str], keys: list[str]) -> None:
    missing = [key for key in keys if not fields.get(key)]
    if missing:
        raise ValueError("missing required field: " + ", ".join(missing))


def game_payload(fields: dict[str, str]) -> dict:
    _require(fields, ["sku", "title", "category", "players", "playtime", "min_age", "copies"])
    players = PLAYERS_RE.match(fields["players"])
    if not players:
        raise ValueError(f"players '{fields['players']}' is not N or N-M")
    playtime = PLAYTIME_RE.match(fields["playtime"])
    if not playtime:
        raise ValueError(f"playtime '{fields['playtime']}' is not a number of minutes")
    return {
        "sku": fields["sku"],
        "title": fields["title"],
        "category": fields["category"],
        "min_players": int(players.group(1)),
        "max_players": int(players.group(2) or players.group(1)),
        "playtime_minutes": int(playtime.group(1)),
        "min_age": fields["min_age"],
        "copies_owned": fields["copies"],
    }


def loan_payload(fields: dict[str, str]) -> dict:
    _require(fields, ["sku", "borrower", "borrowed", "due"])
    returned = fields.get("returned", "none")
    return {
        "sku": fields["sku"],
        "borrower_name": fields["borrower"],
        "borrowed_at": fields["borrowed"],
        "due_at": fields["due"],
        "returned_at": None if returned.lower() == "none" else returned,
    }