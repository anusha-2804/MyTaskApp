import json

import pytest

import task_data
import theme


@pytest.fixture(autouse=True)
def restore_design():
    yield
    theme.set_design(theme.DEFAULT_DESIGN)


def test_every_design_defines_the_same_tokens():
    assert set(theme.IRIS) == set(theme.CADENCE)
    assert set(theme.DESIGN_LABELS) == set(theme.DESIGNS)


def test_set_design_replaces_tokens_and_shared_colour_tables():
    priority_colors = task_data.PRIORITY_COLORS
    order = tuple(priority_colors)

    theme.set_design("cadence")
    assert theme.IS_CADENCE
    assert theme.ACCENT == theme.CADENCE["ACCENT"]
    # Other modules keep references to these dicts, so they change in place.
    assert task_data.PRIORITY_COLORS is priority_colors
    assert priority_colors == theme.CADENCE["PRIORITY_COLORS"]
    assert tuple(priority_colors) == order
    assert task_data.CATEGORY_COLORS == theme.CADENCE["CATEGORY_COLORS"]

    theme.set_design("iris")
    assert not theme.IS_CADENCE
    assert theme.ACCENT == theme.IRIS["ACCENT"]
    assert priority_colors == theme.IRIS["PRIORITY_COLORS"]


def test_unknown_design_falls_back_to_default():
    assert theme.set_design("neon") == theme.DEFAULT_DESIGN
    assert theme.DESIGN == theme.DEFAULT_DESIGN


def test_design_choice_is_saved_and_loaded(tmp_path):
    assert theme.load_saved_design(tmp_path) == theme.DEFAULT_DESIGN
    assert theme.save_design(tmp_path, "cadence")
    assert theme.load_saved_design(tmp_path) == "cadence"


def test_saving_keeps_other_settings(tmp_path):
    (tmp_path / theme.SETTINGS_FILE).write_text(json.dumps({"other": 1}))
    theme.save_design(tmp_path, "cadence")
    saved = json.loads((tmp_path / theme.SETTINGS_FILE).read_text())
    assert saved == {"other": 1, "design": "cadence"}


def test_damaged_or_unknown_saved_design_uses_default(tmp_path):
    (tmp_path / theme.SETTINGS_FILE).write_text(json.dumps({"design": "neon"}))
    assert theme.load_saved_design(tmp_path) == theme.DEFAULT_DESIGN
    (tmp_path / theme.SETTINGS_FILE).write_text("{not json")
    assert theme.load_saved_design(tmp_path) == theme.DEFAULT_DESIGN
