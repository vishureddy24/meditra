import re
from typing import List


def extract_tables_from_text(raw_text: str) -> List[dict]:
    table_rows = []
    lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
    for line in lines:
        match = re.match(r"^(?P<test>[A-Za-z0-9\- ]+?)\s+(?P<value>[0-9]+(?:\.[0-9]+)?)(?:\s*(?P<unit>%|mg/dL|mmol/L|g/dL|%)?)\s*(?P<flag>H|L|High|Low)?$", line)
        if match:
            table_rows.append(
                {
                    "test": match.group("test").strip(),
                    "value": match.group("value"),
                    "unit": match.group("unit") or None,
                    "flag": match.group("flag") or None,
                }
            )
    return table_rows


def extract_key_value_tables(raw_text: str) -> List[dict]:
    table_rows = []
    lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
    for line in lines:
        if ":" in line:
            key, value = line.split(":", 1)
            if any(char.isdigit() for char in value):
                parts = value.strip().split()
                table_rows.append(
                    {
                        "test": key.strip(),
                        "value": parts[0],
                        "unit": parts[1] if len(parts) > 1 else None,
                        "flag": None,
                    }
                )
    return table_rows


def extract_tables(raw_text: str) -> List[dict]:
    return extract_tables_from_text(raw_text) + extract_key_value_tables(raw_text)
