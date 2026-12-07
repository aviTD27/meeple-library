from app.importer.parser import game_payload, read_records


def test_keys_are_case_insensitive_and_values_trimmed():
    [rec] = read_records("record: game\nSKU:  asm-0008 \nTitle:    Jaipur\n")
    assert rec.fields["sku"] == "asm-0008"
    assert rec.fields["title"] == "Jaipur"


def test_title_can_contain_a_colon():
    [rec] = read_records("record: game\ntitle: Ticket to Ride: Europe\n")
    assert rec.fields["title"] == "Ticket to Ride: Europe"


def test_blank_lines_split_records_and_comments_are_ignored():
    records = read_records("record: game\nsku: A\n\n# comment\n\nrecord: loan\nsku: B\n")
    assert [r.fields["record"] for r in records] == ["game", "loan"]
    assert records[1].line == 6


def base_game(**overrides):
    fields = {"sku": "ASM-0001", "title": "Catan", "category": "strategy", "players": "3-4",
              "playtime": "90", "min_age": "10", "copies": "2"}
    fields.update(overrides)
    return fields


def test_players_formats():
    assert game_payload(base_game(players="2"))["max_players"] == 2
    payload = game_payload(base_game(players="3 - 6"))
    assert (payload["min_players"], payload["max_players"]) == (3, 6)


def test_playtime_with_min_suffix():
    assert game_payload(base_game(playtime="60 min"))["playtime_minutes"] == 60