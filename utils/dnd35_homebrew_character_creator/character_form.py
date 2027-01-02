"""
Every character field the creator can edit, and how each is turned into
text and back. No Tk here, so it can be tested without a display.

To add a field to the character, add a line to TABS.
"""
import os
import re

from models.character.dnd35homebrew.mental_status import MentalStatus
from models.character.dnd35homebrew.reputation import Reputation
from models.character.dnd35srd.class_progression import ClassProgression
from models.character.dnd35srd.character_skills import CharacterSkills

# Set automatically, shown read-only.
AUTOMATIC = ("character_id", "date_created", "date_modified", "last_login")

# Set by the game engine, so not part of the sheet.
ENGINE = ("position",)

# Only editable for characters aged 18 or over.
ADULT_ONLY = ("physical_status.libido", "mental_status.arousal")


def _fields(kind, *names):
    return [(name.split(".")[-1].replace("_", " ").title(), name, kind) for name in names]


TABS = {
    "Identity": _fields("text", "name", "first_name", "middle_name", "last_name")
    + _fields("list", "aliases")
    + _fields("int?", "age")
    + _fields("text", "gender", "race", "alignment", "background", "homeland",
              "faith")
    + [("Job", "occupation", "text")]
    + _fields("list", "languages_spoken"),

    "Appearance": _fields("text", "hair_colour", "eye_colour", "skin_colour",
                          "height", "weight", "build")
    + _fields("long", "notable_marks", "description"),

    "Personality": _fields("text", "personality_traits", "ideals", "bonds", "flaws")
    + _fields("long", "personality")
    + [("Public Backstory (anyone can see)", "public_backstory", "long"),
       ("Private Backstory (you and the DM)", "private_backstory", "long")],

    "Abilities": _fields("int?", "strength", "dexterity", "constitution",
                         "intelligence", "wisdom", "charisma")
    + [("Classes (Fighter 2, Wizard 1)", "class_progression", "classes"),
       ("Experience Points", "experience_points", "int")]
    + [("Special Abilities (one per line)", "special_abilities", "lines"),
       ("Skills (name: ranks)", "skills", "skills"),
       ("Skill abilities (name: ability)", "skills.custom_abilities", "skill_abilities")],

    "Health": _fields("float", "physical_status.max_health", "physical_status.current_health",
                      "physical_status.temp_health", "physical_status.nonlethal_damage")
    + _fields("bool", "is_dead")
    + [("Conditions (one per line)", "conditions", "lines")]
    + _fields("float", "physical_status.hunger", "physical_status.thirst",
              "physical_status.stamina", "physical_status.bladder",
              "physical_status.sleep", "physical_status.libido"),

    "Mind": _fields("float", *[f"mental_status.{bar}" for bar in
                               MentalStatus.POSITIVE_BARS
                               + MentalStatus.NEGATIVE_BARS
                               + MentalStatus.NEUTRAL_BARS]),

    "Equipment": [],  # one line per body slot, filled in from the character

    "World": [("Relationships (name: description)", "relationships", "mapping"),
              ("Reputation (faction: -100 to 100)", "reputation_tracker", "reputation"),
              ("Faction rivals (faction: rival, rival)", "faction_relations", "rivals"),
              ("Journal (one entry per line)", "journal", "lines")]
    + _fields("text", "world"),

    "Game": _fields("text", "ruleset", "campaign", "creator_name", "owner_id",
                    "discord_username")
    + _fields("list", "tags")
    + _fields("bool", "playable", "is_public", "adoptable", "hardcore")
    + [("Open to RP", "open_to_rp", "yes/no/unset")],
}


def tabs_for(character):
    tabs = dict(TABS)
    tabs["Equipment"] = [
        (slot.replace("_", " ").title() + " (comma separated)", f"body_slots.{slot}", "items")
        for slot in character.body_slots
    ]
    return tabs


# ----------------------------------------------------------------------
# reading and writing a value
# ----------------------------------------------------------------------
def _get(character, path):
    if path == "faction_relations":
        return character.reputation_tracker.faction_relations
    if path == "reputation_tracker":
        return character.reputation_tracker.reputations
    if path == "skills.custom_abilities":
        return character.skills.custom_abilities
    head, _, tail = path.partition(".")
    value = getattr(character, head)
    if not tail:
        return value
    return value[tail] if isinstance(value, dict) else getattr(value, tail)


def _set(character, path, value):
    if path == "faction_relations":
        character.reputation_tracker.faction_relations = value
    elif path == "reputation_tracker":
        character.reputation_tracker.reputations = value
    elif path == "skills":
        character.skills = CharacterSkills(value, character.skills.custom_abilities)
    elif path == "skills.custom_abilities":
        character.skills = CharacterSkills(dict(character.skills), value)
    else:
        head, _, tail = path.partition(".")
        if not tail:
            setattr(character, head, value)
        elif isinstance(getattr(character, head), dict):
            getattr(character, head)[tail] = value
        else:
            setattr(getattr(character, head), tail, value)


def _item_text(item):
    if not isinstance(item, dict):
        return str(item)
    text = item.get("name", "Weapon")
    if "dmg" in item:
        bonus = item.get("bonus", 0)
        text += f" [{item['dmg']}" + (f" {bonus:+d}]" if bonus else "]")
    return text


def to_text(character, path, kind):
    value = _get(character, path)
    if kind == "bool":
        return bool(value)
    if kind == "yes/no/unset":
        return {True: "Yes", False: "No"}.get(value, "Unset")
    if value is None:
        return ""
    if kind == "float":
        return f"{value:g}"
    if kind == "list":
        return ", ".join(str(v) for v in value)
    if kind == "items":
        return ", ".join(_item_text(v) for v in value)
    if kind == "lines":
        return "\n".join(str(v) for v in value)
    if kind == "classes":
        return ", ".join(f"{n.title()} {lvl}" for n, lvl in value.items())
    if kind == "reputation":
        return "\n".join(f"{n}: {r.score}" for n, r in value.items())
    if kind == "rivals":
        return "\n".join(f"{n}: {', '.join(r)}" for n, r in value.items())
    if kind in ("mapping", "skills", "skill_abilities"):
        return "\n".join(f"{n}: {v}" for n, v in value.items())
    return str(value)


def _pairs(text, label):
    for line in text.splitlines():
        if not line.strip():
            continue
        name, sep, rest = line.partition(":")
        if not sep or not name.strip():
            raise ValueError(f"{label}: each line must look like 'name: value' (got {line!r})")
        yield name.strip(), rest.strip()


def _number(text, label, whole=False):
    try:
        number = float(text)
        if whole and number != int(number):
            raise ValueError
        return int(number) if number == int(number) else number
    except (ValueError, OverflowError):
        raise ValueError(f"{label} must be a {'whole ' if whole else ''}number (got {text!r})")


def _class_names():
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    prefix = "dnd35srd_character_class_progression_"
    return [f[len(prefix):-4] for f in os.listdir(os.path.join(root, "data", "dnd_classes"))
            if f.startswith(prefix)]


def from_text(character, label, path, kind, text):
    """Turn form input into the value to store. Raises ValueError if it is bad."""
    old = _get(character, path)
    if kind == "bool":
        return bool(text)
    if kind == "yes/no/unset":
        return {"Yes": True, "No": False}.get(text)
    text = text.strip()
    if kind == "text":
        return None if not text and old is None else text
    if kind == "long":
        return text
    if kind == "int?":
        return None if not text else _number(text, label, whole=True)
    if kind in ("int", "float"):
        return _number(text or "0", label, whole=kind == "int")
    if kind == "list":
        return [v.strip() for v in text.split(",") if v.strip()]
    if kind == "items":
        known = {_item_text(v): v for v in old}
        items = []
        for entry in (v.strip() for v in text.split(",") if v.strip()):
            weapon = re.fullmatch(r"(.+?)\s*\[(\d+d\d+(?:[+-]\d+)?)(?:\s+([+-]\d+))?\]", entry)
            if entry in known:
                items.append(known[entry])
            elif weapon:
                items.append({"name": weapon[1], "dmg": weapon[2], "bonus": int(weapon[3] or 0)})
            else:
                items.append(entry)
        return items
    if kind == "lines":
        known = {str(v): v for v in old}
        return [known.get(v.strip(), v.strip()) for v in text.splitlines() if v.strip()]
    if kind == "classes":
        names = _class_names()
        progression = ClassProgression()
        for entry in (e.strip() for e in text.split(",") if e.strip()):
            name, _, level = entry.rpartition(" ")
            name = name.strip().lower()
            if name not in names or not level.isdigit() or not 1 <= int(level) <= 20:
                raise ValueError(f"{label}: {entry!r} is not a known class with a level of 1-20")
            progression.set_level(name, int(level))
        return progression
    if kind == "reputation":
        result = {}
        for name, score in _pairs(text, label):
            rep = old.get(name) or Reputation(faction_name=name)
            score = _number(score, label, whole=True)
            if not -100 <= score <= 100:
                raise ValueError(f"{label}: {name} must be between -100 and 100")
            if score != rep.score:
                rep = Reputation(name, rep.score, rep.standing, list(rep.notes))
                rep.adjust_score(score - rep.score)
            result[name] = rep
        return result
    if kind == "rivals":
        return {n: [r.strip() for r in v.split(",") if r.strip()] for n, v in _pairs(text, label)}
    if kind == "mapping":
        return {n: old[n] if n in old and str(old[n]) == v else v for n, v in _pairs(text, label)}
    if kind == "skills":
        return dict(CharacterSkills({n: _number(v, label) for n, v in _pairs(text, label)}))
    if kind == "skill_abilities":
        return CharacterSkills(custom_abilities=dict(_pairs(text, label))).custom_abilities
    raise ValueError(f"Unknown field type: {kind}")


def apply_form(character, values):
    """
    Write {path: input} to the character. All input is checked first, so a
    mistake leaves the character unchanged.
    """
    changes = []
    for fields in tabs_for(character).values():
        for label, path, kind in fields:
            if path not in values or values[path] == to_text(character, path, kind):
                continue  # untouched fields keep their exact value
            changes.append((path, from_text(character, label, path, kind, values[path])))

    new = dict(changes)
    if "name" in new and not new["name"]:
        raise ValueError("Character name cannot be empty.")
    if "occupation" in new and not new["occupation"]:
        raise ValueError("Every character needs a job.")
    if new.get("age") is not None and new["age"] < 0:
        raise ValueError("Age cannot be negative.")

    old_levels = dict(character.class_progression.items())
    for path, value in changes:
        _set(character, path, value)

    if "class_progression" in new:
        _add_class_features(character, old_levels)
    health = ("physical_status.current_health", "physical_status.max_health", "is_dead")
    if any(path in new for path in health):
        character.update_health_state()
    character.enforce_age_limits()


def _add_class_features(character, old_levels):
    for name, level in character.class_progression.items():
        table = character._load_progression_table(name, character._progression_path(name))
        for row in table[old_levels.get(name, 0):level]:
            for special in row["special"]:
                if special not in character.special_abilities:
                    character.special_abilities.append(special)
