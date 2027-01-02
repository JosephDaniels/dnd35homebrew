import ast
import os
import re
import sys
import csv
import uuid
import json
import tempfile
from dataclasses import asdict, is_dataclass
from datetime import date, datetime
from enum import Enum

PROJECT_ROOT = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "..")
)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from models.character.dnd35srd.class_progression import ClassProgression
from models.character.dnd35srd.character_skills import CharacterSkills
from models.character.physical_status import PhysicalStatus
from models.character.dnd35homebrew.mental_status import MentalStatus
from models.character.dnd35homebrew.reputation import Reputation, ReputationTracker

"""
D&D 3.5e Homebrew character sheet.

- Identity fields are stored FLAT (no self.identity object).
- name = canonical display & preferred name. first/middle/last are parts.
- Abilities are None until assigned.
- Validity is explicit: validate() -> (bool, problems).
- Combat surface via properties; HP lives on physical_status.
- Atomic save; from_dict migrates old saves (identity dict, full_name).
"""

ABILITY_KEYS = ("STR", "DEX", "CON", "INT", "WIS", "CHA")
ABILITY_ATTRS = {
    "STR": "strength", "DEX": "dexterity", "CON": "constitution",
    "INT": "intelligence", "WIS": "wisdom", "CHA": "charisma",
}

_SPECIAL_SKIP = {
    "class_progression", "skills",
    "physical_status", "mental_status", "reputation_tracker",
}

# Hit die per class (3.5e SRD)
HIT_DICE = {
    "barbarian": 12, "fighter": 10, "paladin": 10, "cleric": 8, "druid": 8,
    "monk": 8, "ranger": 8, "rogue": 6, "bard": 6, "sorcerer": 4, "wizard": 4,
}
DEATH_HP = -10
ADULT_AGE = 18


def describe_appearance(race="", gender="", age=None, height="", weight="", build="",
                        skin_colour="", hair_colour="", eye_colour="", notable_marks=""):
    """Combine the physical features into a short description. Blanks are skipped."""
    def clean(value):
        return str(value if value is not None else "").strip()

    sentences = []
    who = " ".join(v for v in (clean(gender), clean(race)) if v)
    if clean(age):
        who = f"{who}, age {clean(age)}" if who else f"Age {clean(age)}"
    if who:
        sentences.append(who)

    body = []
    if clean(build):
        body.append(f"{clean(build).lower()} build")
    if clean(height):
        body.append(f"height {clean(height)}")
    if clean(weight):
        body.append(f"weight {clean(weight)}")
    if body:
        sentences.append(", ".join(body))

    colouring = []
    if clean(skin_colour):
        colouring.append(f"{clean(skin_colour).lower()} skin")
    hair = clean(hair_colour).lower()
    if hair:
        colouring.append("a bald head" if hair == "bald" else f"{hair} hair")
    eyes = clean(eye_colour).lower()
    if eyes:
        colouring.append("heterochromia" if eyes == "heterochromia" else f"{eyes} eyes")
    if len(colouring) > 1:
        colouring = [", ".join(colouring[:-1]) + " and " + colouring[-1]]
    sentences += colouring

    marks = clean(notable_marks).rstrip(".")
    if marks:
        sentences.append(f"Notable marks: {marks}")

    return " ".join(s[0].upper() + s[1:] + "." for s in sentences)


class Dnd35HomebrewCharacter:
    def __init__(self, name=""):
        # ---------------- identity / generic character ----------------
        self.character_id = str(uuid.uuid4())
        self.name = name                # canonical display & preferred name
        self.first_name = ""
        self.middle_name = ""
        self.last_name = ""
        self.aliases = []

        self.age = None
        self.gender = ""
        self.race = ""
        self.alignment = ""
        self.background = ""
        self.homeland = None
        self.faith = ""
        self.occupation = ""

        # appearance
        self.description = ""
        self.hair_colour = ""
        self.eye_colour = ""
        self.skin_colour = ""
        self.height = None
        self.weight = None
        self.build = ""
        self.notable_marks = ""

        # personality / background
        self.personality = ""
        self.personality_traits = ""
        self.ideals = ""
        self.bonds = ""
        self.flaws = ""
        self.languages_spoken = []
        self.public_backstory = ""   # anyone can see this
        self.private_backstory = ""  # only the player and the DM should see this

        # campaign / ownership
        self.campaign = None
        self.adoptable = False
        self.creator_name = ""
        self.owner_id = None

        # metadata
        self.tags = []
        self.open_to_rp = None # Defaults to none. True for yes, False for no.
        self.playable = True
        self.is_public = False
        self.discord_username = ""
        self.last_login = datetime.now().isoformat()
        self.date_created = str(date.today())
        self.date_modified = str(date.today())

        # ---------------- D&D rules ----------------
        self.ruleset = "3.5e Homebrew"
        self.hardcore = False
        self.class_progression = ClassProgression()
        self.skills = CharacterSkills()

        self.strength = None
        self.dexterity = None
        self.constitution = None
        self.intelligence = None
        self.wisdom = None
        self.charisma = None

        self.special_abilities = []
        self.conditions = []

        # health / status
        self.is_dead = False
        self.physical_status = PhysicalStatus()
        self.mental_status = MentalStatus()

        # possessions
        self.body_slots = {
            "eyes": [], "face": [], "hat": [], "neck": [], "shoulders": [], "chest": [],
            "upper_undergarment": [], "top": [], "arms": [], "left_wrist": [], "right_wrist": [],
            "left_hand": [], "right_hand": [], "midsection": [], "waist": [],
            "bottoms": [], "crotch": [], "left_thigh": [], "right_thigh": [],
            "knees": [], "left_ankle": [], "right_ankle": [], "left_foot": [], "right_foot": [],
            "rings": [], "piercings": []
        }

        # social / history / world
        self.relationships = {}
        self.reputation_tracker = ReputationTracker()
        self.journal = []
        self.experience_points = 0
        self.position = {"x": 0, "y": 0}
        self.world = "ilymnia"


    def __repr__(self):
        cur, mx = self.hp
        cur_s = "?" if cur is None else int(round(cur))
        mx_s = "?" if mx is None else int(round(mx))
        return f"<player {self.name} HP {cur_s}/{mx_s} AC {self.ac}>"

    # ------------------------------------------------------------------
    # life and death
    # ------------------------------------------------------------------
    @property
    def is_alive(self):
        return not self.is_dead

    @is_alive.setter
    def is_alive(self, value):
        self.is_dead = not value

    @property
    def _is_dead(self):
        return self.is_dead

    @_is_dead.setter
    def _is_dead(self, value):
        self.is_dead = bool(value)

    # ------------------------------------------------------------------
    # paths
    # ------------------------------------------------------------------
    @staticmethod
    def _project_root():
        # character.py lives at models/character/dnd35homebrew/character.py
        # three levels up reaches the project root
        return os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))

    @classmethod
    def _progression_dir(cls):
        return os.path.join(cls._project_root(), "data", "dnd_classes")

    @classmethod
    def _character_sheet_dir(cls):
        return os.path.join(cls._project_root(), "data", "character_sheets")

    # ------------------------------------------------------------------
    # abilities
    # ------------------------------------------------------------------
    def get_ability(self, ability_key):
        attr = ABILITY_ATTRS.get(ability_key.upper())
        if attr is None:
            raise ValueError(f"Unknown ability: {ability_key}")
        return getattr(self, attr)

    def set_ability(self, ability_key, score):
        attr = ABILITY_ATTRS.get(ability_key.upper())
        if attr is None:
            raise ValueError(f"Unknown ability: {ability_key}")
        setattr(self, attr, score)

    def ability_mod(self, ability_key):
        score = self.get_ability(ability_key)
        return None if score is None else (score - 10) // 2

    # ------------------------------------------------------------------
    # progression
    # ------------------------------------------------------------------
    def total_level(self):
        return sum(self.class_progression.values())

    def _progression_path(self, class_name):
        fn = (f"dnd35srd_character_class_progression_"
              f"{class_name.lower().replace(' ', '_')}.csv")
        return os.path.join(self._progression_dir(), fn)

    def _load_progression_table(self, class_name, filepath):
        if not os.path.exists(filepath):
            raise FileNotFoundError(f"Class progression file not found: {filepath}")
        table = []
        with open(filepath, newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                table.append({
                    "level": int(row["level"]),
                    "base_attack_bonus": row["base_attack_bonus"],
                    "fort": int(row["base_fortitude"]),
                    "ref": int(row["base_reflex"]),
                    "will": int(row["base_will"]),
                    "special": [s.strip() for s in row["special"].split(",")] if row["special"] else [],
                })
        return table

    def get_base_attack_bonus(self):
        total = 0
        for class_name, class_level in self.class_progression.items():
            table = self._load_progression_table(class_name, self._progression_path(class_name))
            if class_level < 1 or class_level > len(table):
                raise ValueError(f"Invalid level {class_level} for {class_name}")
            bab_str = table[class_level - 1]["base_attack_bonus"]
            total += int(str(bab_str).split("/")[0])
        return total

    def get_base_save_bonus(self, save_type):
        save_columns = {"fortitude": "fort", "fort": "fort",
                        "reflex": "ref", "ref": "ref", "will": "will"}
        save_type = save_type.lower()
        if save_type not in save_columns:
            raise ValueError(f"Unknown saving throw: {save_type}")
        column = save_columns[save_type]
        total = 0
        for class_name, class_level in self.class_progression.items():
            table = self._load_progression_table(class_name, self._progression_path(class_name))
            if class_level < 1 or class_level > len(table):
                raise ValueError(f"Invalid level {class_level} for {class_name}")
            total += table[class_level - 1][column]
        return total

    def get_saving_throw(self, save_type):
        abilities = {"fortitude": "CON", "fort": "CON",
                     "reflex": "DEX", "ref": "DEX", "will": "WIS"}
        save_type = save_type.lower()
        if save_type not in abilities:
            raise ValueError(f"Unknown saving throw: {save_type}")
        ability_key = abilities[save_type]
        mod = self.ability_mod(ability_key)
        base = self.get_base_save_bonus(save_type)
        return {
            "save_type": save_type,
            "base_bonus": base,
            "ability_name": ABILITY_ATTRS[ability_key],
            "ability_score": self.get_ability(ability_key),
            "ability_modifier": mod,
            "total_bonus": None if mod is None else base + mod,
        }

    def add_class_level(self, class_name, filepath=None):
        if filepath is None:
            filepath = self._progression_path(class_name)
        table = self._load_progression_table(class_name, filepath)
        current_level = self.class_progression.get(class_name, 0)
        if current_level >= len(table):
            print(f"⚠️ No more levels available in {class_name} progression.")
            return
        level_data = table[current_level]
        for s in level_data["special"]:
            if s not in self.special_abilities:
                self.special_abilities.append(s)
        self.class_progression[class_name] = current_level + 1
        print(f"🍠 {self.name} gained a level in {class_name} "
              f"(now {self.class_progression[class_name]})")

    # ------------------------------------------------------------------
    # combat surface
    # ------------------------------------------------------------------
    @property
    def entity_id(self):
        return self.character_id

    @property
    def hp_max(self):
        return getattr(self.physical_status, "max_health", None)

    @hp_max.setter
    def hp_max(self, value):
        self.physical_status.max_health = value

    @property
    def hp_current(self):
        cur = getattr(self.physical_status, "current_health", None)
        if cur is None:
            return None
        temp = getattr(self.physical_status, "temp_health", 0.0) or 0.0
        return cur + temp

    @hp_current.setter
    def hp_current(self, value):
        self.physical_status.current_health = value

    @property
    def hp(self):
        return (self.hp_current, self.hp_max)

    @property
    def ac(self):
        dex = self.ability_mod("DEX")
        return None if dex is None else 10 + dex

    @property
    def bab(self):
        return self.get_base_attack_bonus()

    @property
    def attacks(self):
        out = []
        for slot in ("right_hand", "left_hand"):
            for item in self.body_slots.get(slot, []):
                if isinstance(item, dict) and "dmg" in item:
                    out.append({
                        "name": item.get("name", "Weapon"),
                        "dmg": item["dmg"],
                        "bonus": item.get("bonus", 0),
                    })
        return out or [{"name": "Unarmed", "dmg": "1d3", "bonus": 0}]

    def is_conscious(self):
        cur = self.hp_current
        if self.is_dead or cur is None:
            return False
        nonlethal = getattr(self.physical_status, "nonlethal_damage", 0.0) or 0.0
        return cur > 0 and nonlethal <= cur

    def check_dead(self):
        cur = self.hp_current
        return self.is_dead or (cur is not None and cur <= DEATH_HP)

    def damage(self, amount):
        if amount <= 0:
            return
        temp = getattr(self.physical_status, "temp_health", 0.0) or 0.0
        cur = getattr(self.physical_status, "current_health", 0.0) or 0.0
        if temp > 0:
            absorbed = min(temp, amount)
            self.physical_status.temp_health = temp - absorbed
            amount -= absorbed
        if amount > 0:
            # floor at -10 (3.5e dead threshold)
            self.physical_status.current_health = max(DEATH_HP, cur - amount)
        self.update_health_state()

    def heal(self, amount):
        """Heal a living character. The dead need resurrect()."""
        if amount <= 0 or self.check_dead():
            return
        cur = getattr(self.physical_status, "current_health", 0.0) or 0.0
        mx = self.hp_max or 0
        self.physical_status.current_health = min(mx, cur + amount)
        self.update_health_state()

    def resurrect(self, hit_points=1):
        self.is_dead = False
        self.physical_status.current_health = min(self.hp_max or hit_points, max(1, hit_points))
        self.update_health_state()

    def update_health_state(self):
        """0 is unconscious, -1 to -9 is unconscious and dying, -10 is dead."""
        cur = getattr(self.physical_status, "current_health", None)
        if cur is None:
            return
        for cond in ("wounded", "unconscious", "dying"):
            self.remove_condition(cond)
        if cur <= DEATH_HP:
            self.is_dead = True
        if self.is_dead:
            return
        if cur <= 0:
            self.add_condition("unconscious")
            if cur < 0:
                self.add_condition("dying")
        elif cur <= (self.hp_max or 0) // 2:
            self.add_condition("wounded")

    def starting_hp(self):
        """Max hit die plus Constitution modifier for a first-level character."""
        classes = list(self.class_progression.keys())
        con = self.ability_mod("CON")
        if not classes or classes[0] not in HIT_DICE or con is None:
            return None
        return max(1, HIT_DICE[classes[0]] + con)

    def auto_describe(self):
        return describe_appearance(
            self.race, self.gender, self.age, self.height, self.weight, self.build,
            self.skin_colour, self.hair_colour, self.eye_colour, self.notable_marks)

    def set_starting_hp(self):
        hp = self.starting_hp()
        if hp is not None:
            self.hp_max = hp
            self.hp_current = hp

    def is_minor(self):
        return isinstance(self.age, int) and self.age < ADULT_AGE

    def enforce_age_limits(self):
        """Adult-only stats stay at zero for characters under 18."""
        if self.is_minor():
            self.physical_status.libido = 0
            self.mental_status.arousal = 0

    # ------------------------------------------------------------------
    # conditions / equipment
    # ------------------------------------------------------------------
    def add_condition(self, cond):
        if cond not in self.conditions:
            self.conditions.append(cond)

    def remove_condition(self, cond):
        if cond in self.conditions:
            self.conditions.remove(cond)

    def has_condition(self, cond):
        return cond in self.conditions

    def equip(self, item, slot):
        if slot not in self.body_slots:
            raise ValueError(f"Unknown slot: {slot}")
        self.body_slots[slot].append(item)

    def unequip(self, slot, item_name=None):
        if slot not in self.body_slots:
            raise ValueError(f"Unknown slot: {slot}")
        if item_name is None:
            return self.body_slots[slot].pop() if self.body_slots[slot] else None
        for i, it in enumerate(self.body_slots[slot]):
            if (isinstance(it, dict) and it.get("name") == item_name) or it == item_name:
                return self.body_slots[slot].pop(i)
        return None

    # ------------------------------------------------------------------
    # status / summary
    # ------------------------------------------------------------------

    def get_status(self):
        cur, mx = self.hp
        cur_s = int(round(cur)) if cur is not None else None
        mx_s = int(round(mx)) if mx is not None else None
        conds = ", ".join(self.conditions) if self.conditions else "none"
        return (f"{self.name} | Level {self.total_level()} | "
                f"STR {self.strength}, DEX {self.dexterity}, CON {self.constitution}, "
                f"INT {self.intelligence}, WIS {self.wisdom}, CHA {self.charisma} | "
                f"HP {cur_s}/{mx_s} | AC {self.ac} | BAB {self.bab} | "
                f"Conditions: {conds}")

    def to_combat_summary(self):
        cur, mx = self.hp
        cur_s = int(round(cur)) if cur is not None else None
        mx_s = int(round(mx)) if mx is not None else None
        return {
            "name": self.name,
            "race": self.race,
            "level": self.total_level(),
            "hp": f"{cur_s}/{mx_s}",
            "ac": self.ac,
            "bab": self.bab,
            "conditions": list(self.conditions),
            "attacks": [a["name"] for a in self.attacks],
        }

    # ------------------------------------------------------------------
    # validity
    # ------------------------------------------------------------------
    def validate(self):
        problems = []

        for key in ABILITY_KEYS:
            val = self.get_ability(key)
            if val is None:
                problems.append(f"Ability {key} is unassigned")
            elif not isinstance(val, int):
                problems.append(f"Ability {key} must be an int, got {type(val).__name__}")

        if not self.class_progression:
            problems.append("No class levels assigned")
        else:
            for class_name, level in self.class_progression.items():
                if not isinstance(level, int) or level < 1:
                    problems.append(f"Invalid level {level!r} for {class_name}")
                else:
                    path = self._progression_path(class_name)
                    if not os.path.exists(path):
                        problems.append(f"Progression CSV missing for {class_name}: {path}")

        if self.hp_max is None:
            problems.append("hp_max unset (physical_status.max_health)")
        elif not isinstance(self.hp_max, (int, float)) or self.hp_max <= 0:
            problems.append(f"hp_max must be positive, got {self.hp_max!r}")

        if self.hp_current is None:
            problems.append("hp_current unset (physical_status.current_health)")
        elif isinstance(self.physical_status.current_health, (int, float)) and self.hp_max:
            if self.physical_status.current_health > self.hp_max:
                problems.append("hp_current exceeds hp_max")

        if self.class_progression:
            try:
                self.get_base_attack_bonus()
            except Exception as e:
                problems.append(f"BAB calculation failed: {e}")

        for slot, items in self.body_slots.items():
            if not isinstance(items, list):
                problems.append(f"Slot {slot} is not a list")
                continue
            for it in items:
                if isinstance(it, dict) and "dmg" in it and not isinstance(it["dmg"], str):
                    problems.append(f"Slot {slot} item has non-string dmg")

        return (len(problems) == 0, problems)

    def is_valid(self):
        return self.validate()[0]

    # ------------------------------------------------------------------
    # save / load (atomic)
    # ------------------------------------------------------------------
    def _default_save_path(self):
        """A safe file name that never overwrites a different character."""
        stem = re.sub(r"[^\w\-]+", "_", self.name.strip().lower()).strip("_") or "unnamed"
        d = self._character_sheet_dir()
        path = os.path.join(d, stem + ".json")
        if os.path.exists(path):
            try:
                with open(path, encoding="utf-8") as f:
                    same = json.load(f).get("character_id") == self.character_id
            except (OSError, ValueError, AttributeError):
                same = False
            if not same:
                path = os.path.join(d, f"{stem}_{self.character_id[:8]}.json")
        return path

    @staticmethod
    def _json_default(value):
        if is_dataclass(value):
            return asdict(value)
        if isinstance(value, Enum):
            return value.value
        return str(value)

    def save_to_json(self, filepath=None):
        self.date_modified = str(date.today())
        self.enforce_age_limits()

        if filepath is None:
            filepath = getattr(self, "_filepath", None) or self._default_save_path()
        os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)

        special = _SPECIAL_SKIP | {"relationships", "_filepath"}
        data = {k: v for k, v in self.__dict__.items() if k not in special}
        data["is_alive"] = self.is_alive
        data["class_progression"] = self.class_progression.to_dict()
        data["skills"] = self.skills.to_dict()
        data["physical_status"] = self.physical_status.__dict__
        data["mental_status"] = self.mental_status.__dict__
        data["reputation_tracker"] = self.reputation_tracker.reputations
        data["faction_relations"] = self.reputation_tracker.faction_relations
        data["relationships"] = self.relationships

        tmp = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8",
                dir=os.path.dirname(os.path.abspath(filepath)),
                suffix=".tmp", delete=False
            ) as f:
                tmp = f.name
                json.dump(data, f, indent=4, ensure_ascii=False,
                          default=self._json_default)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, filepath)
            self._filepath = filepath
        except Exception:
            if tmp and os.path.exists(tmp):
                os.remove(tmp)
            raise
        return filepath

    @classmethod
    def from_json(cls, filepath):
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
        character = cls.from_dict(data)
        character._filepath = filepath
        return character

    @classmethod
    def from_dict(cls, data):
        data = data.copy()

        # --- migrate old saves ---
        identity = data.pop("identity", None)
        if isinstance(identity, dict):
            for k, v in identity.items():
                data.setdefault(k, v)

        # Older saves can hold nulls or lists where the sheet expects text.
        for key in ("name", "ruleset"):
            if data.get(key) is None:
                data.pop(key, None)
        for key in ("personality_traits", "ideals", "bonds", "flaws"):
            if isinstance(data.get(key), list):
                data[key] = ", ".join(str(v) for v in data[key])

        old_full = data.pop("full_name", None)
        if old_full and not data.get("name"):
            data["name"] = old_full

        cls._migrate_backstory(data)
        # Hunger and thirst live on physical_status only.
        data.pop("hunger", None)
        data.pop("thirst", None)

        character = cls(data.get("name", "Unnamed Character"))

        # Old saves carried three life/death flags; is_dead is now the only one.
        data.pop("_is_dead", None)
        data.pop("is_alive", None)
        data.pop("_filepath", None)
        faction_relations = data.pop("faction_relations", None)

        for key, value in data.items():
            if key in _SPECIAL_SKIP:
                continue
            setattr(character, key, value)

        if isinstance(data.get("class_progression"), dict):
            prog = ClassProgression()
            if hasattr(prog, "from_dict"):
                prog = ClassProgression.from_dict(data["class_progression"])
            else:
                prog.__dict__.update(data["class_progression"])
            character.class_progression = prog

        if isinstance(data.get("skills"), dict):
            sk = CharacterSkills()
            if hasattr(sk, "from_dict"):
                sk = CharacterSkills.from_dict(data["skills"])
            else:
                sk.__dict__.update(data["skills"])
            character.skills = sk

        if isinstance(data.get("physical_status"), dict):
            for k, v in data["physical_status"].items():
                setattr(character.physical_status, k, v)

        if isinstance(data.get("mental_status"), dict):
            for k, v in data["mental_status"].items():
                setattr(character.mental_status, k, v)

        if isinstance(data.get("reputation_tracker"), dict):
            reputations = {}
            for faction, value in data["reputation_tracker"].items():
                if isinstance(value, dict):
                    reputations[faction] = Reputation(**value)
                elif isinstance(value, Reputation):
                    reputations[faction] = value
                else:
                    reputations[faction] = cls._parse_old_reputation(faction, value)
            character.reputation_tracker.reputations = reputations

        if isinstance(faction_relations, dict):
            character.reputation_tracker.faction_relations = faction_relations

        cur = character.physical_status.current_health
        if cur is not None and cur <= DEATH_HP:
            character.is_dead = True

        return character

    @staticmethod
    def _migrate_backstory(data):
        """Move old history fields to the backstory fields without losing text."""
        public = data.pop("public_history", None)
        if public and not data.get("public_backstory"):
            data["public_backstory"] = public
        # Plain "history" had no stated audience, so it is kept private.
        private = [data.get("private_backstory"), data.pop("private_history", None),
                   data.pop("history", None)]
        private = "\n\n".join(str(text) for text in private if text)
        if private:
            data["private_backstory"] = private

    @staticmethod
    def _parse_old_reputation(faction, value):
        """Recover reputations that older saves wrote out as plain text."""
        rep = Reputation(faction_name=faction)
        found = re.search(r"score=(-?\d+), standing='(\w+)'", str(value))
        if found:
            rep.score, rep.standing = int(found[1]), found[2]
            notes = re.search(r"notes=(\[.*\])\)$", str(value))
            if notes:
                try:
                    rep.notes = list(ast.literal_eval(notes[1]))
                except (ValueError, SyntaxError):
                    rep.notes = [notes[1]]
        else:
            rep.notes = [str(value)]
        return rep

    @staticmethod
    def upgrade_schema(data):
        defaults = Dnd35HomebrewCharacter().__dict__.copy()
        for k in ("identity", "physical_status", "mental_status",
                  "class_progression", "skills", "reputation_tracker"):
            defaults.pop(k, None)
        for k, v in defaults.items():
            if k not in data:
                data[k] = v.to_dict() if hasattr(v, "to_dict") else v
        data.setdefault("journal", [])
        return data