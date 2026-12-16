"""Every configured family has a drawing in static/js/art.js, and every drawing exists."""

import re

from device_map import config, settings

ART_JS = settings.PROJECT_ROOT / "static" / "js" / "art.js"
DRAWINGS = settings.PROJECT_ROOT / "static" / "img" / "families"


def test_every_family_has_a_drawing():
    mapping = dict(re.findall(r'^\s+"?([^":\n]+?)"?: "([a-z]+)",$', ART_JS.read_text(), re.M))
    families = {code.family for code in config.load()}
    assert families <= mapping.keys(), families - mapping.keys()
    for name in mapping.values():
        assert (DRAWINGS / f"{name}.svg").is_file(), name
