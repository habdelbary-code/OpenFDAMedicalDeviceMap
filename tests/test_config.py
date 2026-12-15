import pytest

from device_map import config


def entry(**overrides):
    base = {
        "code": "FYA",
        "family": "Gowns",
        "role": "original",
        "name": "Gown, Surgical",
        "regulation_number": "878.4040",
        "device_class": "2",
    }
    return base | overrides


def test_real_file_loads():
    codes = config.load()
    assert 8 <= len(codes) <= 14
    assert len({c.code for c in codes}) == len(codes)
    assert {c.role for c in codes} == {"original", "reprocessed"}
    assert all(isinstance(c, config.ProductCode) for c in codes)


def test_entries_are_frozen():
    code = config.load()[0]
    with pytest.raises(AttributeError):
        code.role = "reprocessed"


def test_empty_regulation_number_is_allowed():
    # Unclassified codes, such as LFL, have no regulation number.
    (parsed,) = config.parse({"product_code": [entry(code="LFL", regulation_number="")]})
    assert parsed.regulation_number == ""


def test_load_reads_a_file(tmp_path):
    path = tmp_path / "codes.toml"
    path.write_text(
        '[[product_code]]\ncode = "FYA"\nfamily = "Gowns"\nrole = "original"\n'
        'name = "Gown, Surgical"\nregulation_number = "878.4040"\ndevice_class = "2"\n'
    )
    assert config.load(path)[0].code == "FYA"


@pytest.mark.parametrize(
    ("entries", "message"),
    [
        ([entry(), entry()], "Entry 2 ('FYA'): duplicate code"),
        ([entry(code="fya")], "Entry 1 ('fya'): code must be three capital letters"),
        ([entry(code="FYAA")], "Entry 1 ('FYAA'): code must be three capital letters"),
        ([entry(role="reusable")], "Entry 1 ('FYA'): role must be one of"),
        ([entry(name="  ")], "Entry 1 ('FYA'): name is empty"),
        ([entry(family="")], "Entry 1 ('FYA'): family is empty"),
        ([entry(code=123)], "Entry 1 (123): every value must be text"),
        ([{"code": "FYA"}], "Entry 1 ('FYA'): missing family"),
        ([entry(colour="red")], "Entry 1 ('FYA'): unknown key colour"),
    ],
)
def test_rejections_name_the_entry(entries, message):
    with pytest.raises(config.ConfigError, match=message.replace("(", r"\(").replace(")", r"\)")):
        config.parse({"product_code": entries})


def test_no_entries_rejected():
    with pytest.raises(config.ConfigError, match="No \\[\\[product_code\\]\\] entries"):
        config.parse({})
