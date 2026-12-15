"""The README's scope table must match config/product_codes.toml, row for row."""

from device_map import config, settings


def scope_table_rows() -> list[str]:
    text = (settings.PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
    section = text.split("\n## Scope\n", 1)[1].split("\n## ", 1)[0]
    rows = [line.strip() for line in section.splitlines() if line.startswith("|")]
    return rows[2:]  # skip the header and separator lines


def expected_rows() -> list[str]:
    return [
        f"| {c.family} | {c.code} | {c.name} | {c.role} | {c.regulation_number or 'unclassified'} |"
        for c in config.load()
    ]


def test_scope_table_matches_config():
    assert scope_table_rows() == expected_rows()
