
import os
import json
import pytest
import tempfile

from models.character.dnd35homebrew.character import (
    Dnd35HomebrewCharacter
)


# ============================================================
# FIXTURES
# ============================================================

@pytest.fixture
def character():
    """Create a fresh character for each test."""
    char = Dnd35HomebrewCharacter("Test Character")

    char.strength = 14
    char.dexterity = 16
    char.constitution = 12
    char.intelligence = 10
    char.wisdom = 12
    char.charisma = 8

    char.hp_max = 20
    char.hp_current = 20

    return char


@pytest.fixture
def progression_table():
    """Mock Fighter progression table."""
    return [
        {
            "level": 1,
            "base_attack_bonus": "+1",
            "fort": 2,
            "ref": 0,
            "will": 0,
            "special": ["Bonus Feat"]
        },
        {
            "level": 2,
            "base_attack_bonus": "+2",
            "fort": 3,
            "ref": 0,
            "will": 0,
            "special": []
        },
        {
            "level": 3,
            "base_attack_bonus": "+3",
            "fort": 3,
            "ref": 1,
            "will": 1,
            "special": []
        }
    ]


# ============================================================
# INITIALIZATION
# ============================================================

def test_character_initialization(character):
    assert character.name == "Test Character"
    assert character.ruleset == "3.5e Homebrew"
    assert character.character_id is not None
    assert character.is_alive is True
    assert character.is_dead is False
    assert character.class_progression is not None
    assert character.skills is not None
    assert character.physical_status is not None
    assert character.mental_status is not None


def test_unique_character_ids():
    char1 = Dnd35HomebrewCharacter("One")
    char2 = Dnd35HomebrewCharacter("Two")

    assert char1.character_id != char2.character_id


# ============================================================
# ABILITIES
# ============================================================

@pytest.mark.parametrize(
    "ability, expected",
    [
        ("STR", 14),
        ("DEX", 16),
        ("CON", 12),
        ("INT", 10),
        ("WIS", 12),
        ("CHA", 8),
    ]
)
def test_get_ability(character, ability, expected):
    assert character.get_ability(ability) == expected


def test_set_ability(character):
    character.set_ability("STR", 18)
    assert character.strength == 18


def test_ability_modifiers(character):
    assert character.ability_mod("STR") == 2
    assert character.ability_mod("DEX") == 3
    assert character.ability_mod("CON") == 1
    assert character.ability_mod("INT") == 0
    assert character.ability_mod("CHA") == -1


def test_unassigned_ability_modifier():
    char = Dnd35HomebrewCharacter()

    assert char.ability_mod("STR") is None


def test_invalid_ability():
    char = Dnd35HomebrewCharacter()

    with pytest.raises(ValueError):
        char.get_ability("LCK")


# ============================================================
# CLASS PROGRESSION
# ============================================================

def test_total_level(character):
    character.class_progression["Fighter"] = 3
    character.class_progression["Wizard"] = 2

    assert character.total_level() == 5


def test_base_attack_bonus(character, progression_table, monkeypatch):
    character.class_progression["Fighter"] = 3

    monkeypatch.setattr(
        character,
        "_load_progression_table",
        lambda name, path: progression_table
    )

    assert character.get_base_attack_bonus() == 3


def test_base_saving_throws(character, progression_table, monkeypatch):
    character.class_progression["Fighter"] = 2

    monkeypatch.setattr(
        character,
        "_load_progression_table",
        lambda name, path: progression_table
    )

    assert character.get_base_save_bonus("fortitude") == 3
    assert character.get_base_save_bonus("reflex") == 0
    assert character.get_base_save_bonus("will") == 0


def test_saving_throw_with_ability_modifier(
    character, progression_table, monkeypatch
):
    character.class_progression["Fighter"] = 1

    monkeypatch.setattr(
        character,
        "_load_progression_table",
        lambda name, path: progression_table
    )

    result = character.get_saving_throw("fortitude")

    assert result["base_bonus"] == 2
    assert result["ability_modifier"] == 1
    assert result["total_bonus"] == 3


def test_invalid_saving_throw(character):
    with pytest.raises(ValueError):
        character.get_base_save_bonus("luck")


def test_add_class_level(character, progression_table, monkeypatch):
    monkeypatch.setattr(
        character,
        "_load_progression_table",
        lambda name, path: progression_table
    )

    character.add_class_level("Fighter")

    assert character.class_progression["Fighter"] == 1
    assert "Bonus Feat" in character.special_abilities


def test_add_multiple_class_levels(character, progression_table, monkeypatch):
    monkeypatch.setattr(
        character,
        "_load_progression_table",
        lambda name, path: progression_table
    )

    character.add_class_level("Fighter")
    character.add_class_level("Fighter")

    assert character.class_progression["Fighter"] == 2
    assert character.total_level() == 2


# ============================================================
# COMBAT
# ============================================================

def test_armor_class(character):
    assert character.ac == 13


def test_hp_properties(character):
    assert character.hp_max == 20
    assert character.hp_current == 20
    assert character.hp == (20, 20)


def test_damage(character):
    character.damage(5)

    assert character.hp_current == 15


def test_temporary_hp_absorbs_damage(character):
    character.physical_status.temp_health = 5

    character.damage(3)

    assert character.hp_current == 22
    assert character.physical_status.current_health == 20
    assert character.physical_status.temp_health == 2


def test_damage_exceeds_temporary_hp(character):
    character.physical_status.temp_health = 3

    character.damage(5)

    assert character.hp_current == 18
    assert character.physical_status.current_health == 18
    assert character.physical_status.temp_health == 0


def test_healing(character):
    character.damage(5)
    character.heal(3)

    assert character.hp_current == 18


def test_healing_cannot_exceed_maximum(character):
    character.heal(100)

    assert character.hp_current == 20


def test_damage_adds_wounded_condition(character):
    character.damage(12)

    assert character.has_condition("wounded")


def test_damage_causes_dying_state(character):
    character.damage(20)

    assert character.is_alive is False
    assert character._is_dead is True
    assert character.has_condition("dying")


def test_healing_removes_dying_state(character):
    character.damage(20)
    character.heal(5)

    assert character.is_alive is True
    assert character._is_dead is False
    assert not character.has_condition("dying")


def test_is_conscious(character):
    assert character.is_conscious() is True

    character.damage(20)

    assert character.is_conscious() is False


def test_check_dead(character):
    assert character.check_dead() is False

    character._is_dead = True

    assert character.check_dead() is True


# ============================================================
# CONDITIONS
# ============================================================

def test_add_condition(character):
    character.add_condition("poisoned")

    assert character.has_condition("poisoned")


def test_conditions_cannot_duplicate(character):
    character.add_condition("poisoned")
    character.add_condition("poisoned")

    assert character.conditions.count("poisoned") == 1


def test_remove_condition(character):
    character.add_condition("stunned")
    character.remove_condition("stunned")

    assert not character.has_condition("stunned")


def test_remove_nonexistent_condition(character):
    character.remove_condition("nonexistent")


# ============================================================
# EQUIPMENT
# ============================================================

def test_equip_item(character):
    sword = {
        "name": "Iron Sword",
        "dmg": "1d8",
        "bonus": 2
    }

    character.equip(sword, "right_hand")

    assert sword in character.body_slots["right_hand"]


def test_unequip_item(character):
    sword = {"name": "Iron Sword", "dmg": "1d8"}

    character.equip(sword, "right_hand")
    removed = character.unequip("right_hand")

    assert removed == sword
    assert character.body_slots["right_hand"] == []


def test_unequip_by_name(character):
    sword = {"name": "Iron Sword", "dmg": "1d8"}

    character.equip(sword, "right_hand")

    removed = character.unequip("right_hand", "Iron Sword")

    assert removed == sword


def test_invalid_equipment_slot(character):
    with pytest.raises(ValueError):
        character.equip("Sword", "backpack")


def test_attack_list(character):
    character.equip(
        {"name": "Iron Sword", "dmg": "1d8", "bonus": 2},
        "right_hand"
    )

    attacks = character.attacks

    assert len(attacks) == 1
    assert attacks[0]["name"] == "Iron Sword"
    assert attacks[0]["dmg"] == "1d8"


def test_unarmed_attack(character):
    assert character.attacks == [
        {"name": "Unarmed", "dmg": "1d3", "bonus": 0}
    ]


# ============================================================
# VALIDATION
# ============================================================

def test_valid_character(character, tmp_path, monkeypatch):
    character.class_progression["Fighter"] = 1

    progression_file = tmp_path / "fighter.csv"
    progression_file.touch()

    monkeypatch.setattr(
        character,
        "_progression_path",
        lambda name: str(progression_file)
    )

    monkeypatch.setattr(
        character,
        "get_base_attack_bonus",
        lambda: 1
    )

    valid, problems = character.validate()

    assert valid is True, problems
    assert problems == []


def test_validation_detects_missing_abilities(character):
    character.strength = None

    valid, problems = character.validate()

    assert valid is False
    assert any("STR" in problem for problem in problems)


def test_validation_detects_missing_class(character):
    valid, problems = character.validate()

    assert valid is False
    assert any("No class levels" in p for p in problems)


def test_validation_detects_invalid_hp(character):
    character.hp_max = -10

    valid, problems = character.validate()

    assert valid is False
    assert any("hp_max" in p for p in problems)


# ============================================================
# STATUS AND SUMMARIES
# ============================================================

def test_get_status(character):
    status = character.get_status()

    assert "Test Character" in status
    assert "STR 14" in status
    assert "DEX 16" in status
    assert "HP 20/20" in status


def test_combat_summary(character):
    summary = character.to_combat_summary()

    assert summary["name"] == "Test Character"
    assert summary["level"] == 0
    assert summary["hp"] == "20/20"
    assert summary["ac"] == 13
    assert isinstance(summary["conditions"], list)
    assert isinstance(summary["attacks"], list)


def test_repr(character):
    result = repr(character)

    assert "Test Character" in result
    assert "HP 20/20" in result
    assert "AC 13" in result


# ============================================================
# SAVE / LOAD
# ============================================================

def test_save_and_load(character, tmp_path):
    character.class_progression["Fighter"] = 1
    character.add_condition("blessed")

    filepath = tmp_path / "character.json"

    character.save_to_json(str(filepath))

    assert filepath.exists()

    loaded = Dnd35HomebrewCharacter.from_json(str(filepath))

    assert loaded.name == character.name
    assert loaded.strength == character.strength
    assert loaded.dexterity == character.dexterity
    assert loaded.hp_current == character.hp_current
    assert loaded.hp_max == character.hp_max
    assert loaded.class_progression["Fighter"] == 1
    assert loaded.has_condition("blessed")


def test_save_creates_valid_json(character, tmp_path):
    filepath = tmp_path / "character.json"

    character.save_to_json(str(filepath))

    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)

    assert data["name"] == "Test Character"
    assert data["ruleset"] == "3.5e Homebrew"


def test_from_dict(character):
    data = {
        "name": "Recovered Character",
        "strength": 18,
        "dexterity": 14,
        "constitution": 12,
        "intelligence": 10,
        "wisdom": 10,
        "charisma": 8
    }

    loaded = Dnd35HomebrewCharacter.from_dict(data)

    assert loaded.name == "Recovered Character"
    assert loaded.strength == 18
    assert loaded.dexterity == 14


def test_legacy_identity_migration():
    data = {
        "identity": {
            "name": "Legacy Hero",
            "race": "Elf"
        }
    }

    loaded = Dnd35HomebrewCharacter.from_dict(data)

    assert loaded.name == "Legacy Hero"
    assert loaded.race == "Elf"


def test_legacy_full_name_migration():
    data = {
        "full_name": "Old Character Name"
    }

    loaded = Dnd35HomebrewCharacter.from_dict(data)

    assert loaded.name == "Old Character Name"


# ============================================================
# SCHEMA UPGRADE
# ============================================================

def test_upgrade_schema():
    data = {
        "name": "Old Character",
        "strength": 15
    }

    upgraded = Dnd35HomebrewCharacter.upgrade_schema(data)

    assert upgraded["name"] == "Old Character"
    assert upgraded["strength"] == 15

    assert "character_id" in upgraded
    assert "journal" in upgraded
    assert "class_progression" not in upgraded


# ============================================================
# END
# ============================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
