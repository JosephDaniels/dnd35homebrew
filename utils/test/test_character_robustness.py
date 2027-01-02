import json

import pytest

from models.character.dnd35homebrew.character import Dnd35HomebrewCharacter
from utils.dnd35_homebrew_character_creator import character_form as form


@pytest.fixture
def hero():
    char = Dnd35HomebrewCharacter("Hero")
    for key in ("STR", "DEX", "CON", "INT", "WIS", "CHA"):
        char.set_ability(key, 14)
    char.age = 30
    char.class_progression["fighter"] = 1
    char.set_starting_hp()
    return char


def reload(char, tmp_path):
    return Dnd35HomebrewCharacter.from_json(char.save_to_json(str(tmp_path / "c.json")))


def test_zero_hp_is_unconscious_not_dead(hero):
    hero.damage(hero.hp_max)
    assert hero.has_condition("unconscious") and hero.is_alive
    assert not hero.is_conscious() and not hero.has_condition("dying")


def test_minus_ten_is_dead(hero):
    hero.damage(hero.hp_max + 9)
    assert hero.is_alive and hero.has_condition("dying")
    hero.damage(1)
    assert hero.is_dead


def test_healing_does_not_raise_the_dead(hero, tmp_path):
    hero.damage(100)
    hero.heal(50)
    assert hero.is_dead and hero.hp_current == -10
    assert reload(hero, tmp_path).check_dead()
    hero.resurrect()
    assert hero.is_alive and hero.hp_current == 1


def test_temp_hp_is_valid(hero):
    hero.physical_status.temp_health = 5
    assert hero.validate() == (True, [])


def test_starting_hp(hero):
    assert hero.hp_max == 12  # d10 + 2


def test_reputation_survives_saving(hero, tmp_path):
    hero.reputation_tracker.adjust("Guild", 30, "helped")
    hero.reputation_tracker.faction_relations = {"Guild": ["Watch"]}
    loaded = reload(hero, tmp_path)
    loaded.reputation_tracker.adjust("Guild", 10)
    assert loaded.reputation_tracker.get("Guild").score == 40
    assert loaded.reputation_tracker.get("Watch").score == -5


def test_old_text_reputation_is_recovered():
    old = "Reputation(faction_name='Guild', score=30, standing='Accepted', notes=['helped'])"
    char = Dnd35HomebrewCharacter.from_dict({"name": "Old", "reputation_tracker": {"Guild": old}})
    rep = char.reputation_tracker.get("Guild")
    assert (rep.score, rep.standing, rep.notes) == (30, "Accepted", ["helped"])


def test_odd_and_duplicate_names_save_safely(tmp_path, monkeypatch):
    monkeypatch.setattr(Dnd35HomebrewCharacter, "_character_sheet_dir",
                        classmethod(lambda cls: str(tmp_path)))
    first = Dnd35HomebrewCharacter("../A/B").save_to_json()
    second = Dnd35HomebrewCharacter("../A/B").save_to_json()
    assert first != second
    assert len(list(tmp_path.glob("*.json"))) == 2


def test_form_covers_every_saved_field(hero, tmp_path):
    with open(hero.save_to_json(str(tmp_path / "c.json"))) as f:
        saved = json.load(f)
    paths = {path for fields in form.tabs_for(hero).values() for _, path, _ in fields}
    covered = {p.split(".")[0] for p in paths} | set(form.AUTOMATIC) | set(form.ENGINE) | {"is_alive"}
    assert set(saved) - covered == set()
    for group in ("physical_status", "mental_status"):
        assert {f"{group}.{k}" for k in saved[group]} <= paths


SAMPLES = {"text": "abc", "long": "two\nlines", "int?": "15", "int": "7", "float": "42",
           "list": "one, two", "lines": "one\ntwo", "bool": True, "yes/no/unset": "Yes",
           "items": "Rope, Longsword [1d8 +1]", "classes": "Fighter 2, Wizard 1",
           "mapping": "Bob: friend", "reputation": "Guild: 25", "rivals": "Guild: Watch",
           "skills": "climb: 4", "skill_abilities": "climb: dexterity"}


def test_every_field_can_be_filled_and_reloaded(hero, tmp_path):
    values = {path: SAMPLES[kind]
              for fields in form.tabs_for(hero).values() for _, path, kind in fields}
    values["is_dead"] = False
    values["physical_status.max_health"] = "50"
    form.apply_form(hero, values)
    loaded = reload(hero, tmp_path)
    for fields in form.tabs_for(loaded).values():
        for _, path, kind in fields:
            assert form.to_text(loaded, path, kind) == form.to_text(hero, path, kind), path
            if path not in ("conditions", "special_abilities"):
                assert form.to_text(loaded, path, kind) not in ("", "Unset"), path


def test_bad_input_changes_nothing(hero):
    with pytest.raises(ValueError):
        form.apply_form(hero, {"name": "New", "strength": "lots"})
    assert hero.name == "Hero" and hero.strength == 14


def test_untouched_form_changes_nothing(hero):
    before = json.dumps(hero.__dict__, default=repr)
    form.apply_form(hero, {path: form.to_text(hero, path, kind)
                           for fields in form.tabs_for(hero).values() for _, path, kind in fields})
    assert json.dumps(hero.__dict__, default=repr).count("abc") == before.count("abc")
    assert hero.strength == 14


def test_adult_stats_are_zero_for_minors(hero):
    form.apply_form(hero, {"age": "12"})
    assert hero.physical_status.libido == 0 and hero.mental_status.arousal == 0


def test_old_save_with_nulls_and_lists_loads():
    char = Dnd35HomebrewCharacter.from_dict(
        {"name": None, "ruleset": None, "identity": {"ideals": ["Honor", "Peace"]}})
    assert char.name == "Unnamed Character" and char.ruleset == "3.5e Homebrew"
    assert char.ideals == "Honor, Peace"


def test_old_history_fields_move_to_backstory():
    char = Dnd35HomebrewCharacter.from_dict(
        {"name": "Old", "public_history": "seen", "private_history": "secret",
         "history": "notes", "hunger": 3, "thirst": 4})
    assert char.public_backstory == "seen"
    assert char.private_backstory == "secret\n\nnotes"
    for gone in ("public_history", "private_history", "history", "hunger", "thirst"):
        assert not hasattr(char, gone)


def test_auto_describe_combines_features():
    char = Dnd35HomebrewCharacter("D")
    char.race, char.gender, char.age = "Dwarf", "Female", 30
    char.height, char.build, char.hair_colour = "4ft", "Stocky", "Bald"
    char.eye_colour, char.notable_marks = "Green", "scarred chin."
    assert char.auto_describe() == (
        "Female Dwarf, age 30. Stocky build, height 4ft. A bald head and green eyes. "
        "Notable marks: scarred chin.")
    assert Dnd35HomebrewCharacter("E").auto_describe() == ""


def test_job_cannot_be_cleared(hero):
    hero.occupation = "Baker"
    with pytest.raises(ValueError):
        form.apply_form(hero, {"occupation": ""})
