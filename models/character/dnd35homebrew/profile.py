"""
Public and private profile builders for Dnd35HomebrewCharacter.

Pure functions: character in, string out. No Discord, no I/O.
"""
import ast


class LegacyCharacterSheetError(Exception):
    """Old-format sheet (has a nested `.identity` object) — refuse, don't migrate."""
    pass


def _guard_legacy(char):
    if hasattr(char, "identity"):
        raise LegacyCharacterSheetError(
            f"{getattr(char, 'name', '<unnamed>')!r} is an old-format character "
            f"sheet (has a legacy `identity` object). Re-save it through "
            f"Dnd35HomebrewCharacter.from_json() to migrate, or recreate the "
            f"character."
        )


def ability_modifier(score: int) -> int:
    return (score - 10) // 2


def _full_name(char) -> str:
    """FIRST MIDDLE LAST from parts, falling back to char.name."""
    parts = [p for p in (char.first_name, char.middle_name, char.last_name) if p]
    if parts:
        return " ".join(parts).upper()
    return (char.name or "Unknown").upper()


def _format_ability(label: str, score) -> str:
    if score is None:
        return f"{label} —"
    return f"{label} {score} ({ability_modifier(score):+})"


def _parse_pairs(value):
    if not value:
        return []
    if isinstance(value, str):
        try:
            parsed = ast.literal_eval(value)
            if isinstance(parsed, tuple) and len(parsed) == 2 and isinstance(parsed[0], str):
                return [parsed]
            if isinstance(parsed, (list, tuple)):
                return list(parsed)
        except (ValueError, SyntaxError):
            return [value]
    if isinstance(value, (list, tuple)):
        return list(value)
    return [value]


def _format_pairs(pairs):
    pairs = _parse_pairs(pairs)
    if not pairs:
        return "None"
    names = []
    for item in pairs:
        if isinstance(item, (list, tuple)) and len(item) >= 1:
            names.append(str(item[0]))
        else:
            names.append(str(item))
    return ", ".join(names)


def format_open_to_rp(char) -> str:
    value = getattr(char, "open_to_rp", None)
    if value is True:
        return "Yes"
    if value is False:
        return "No"
    return "Unset"


def _format_relationship_list(value) -> str:
    if not value:
        return "None"
    if isinstance(value, str):
        return value
    if isinstance(value, (list, tuple, set)):
        names = []
        for item in value:
            if isinstance(item, dict):
                names.append(str(item.get("name") or item.get("character") or item))
            else:
                names.append(str(item))
        return ", ".join(names) if names else "None"
    if isinstance(value, dict):
        names = [str(v.get("name", k) if isinstance(v, dict) else k) for k, v in value.items()]
        return ", ".join(names) if names else "None"
    return str(value)


def _split_relationships(relationships) -> tuple[str, str]:
    if not relationships:
        return "None", "None"
    if isinstance(relationships, dict) and (
        "friends" in relationships or "enemies" in relationships
    ):
        return (
            _format_relationship_list(relationships.get("friends")),
            _format_relationship_list(relationships.get("enemies")),
        )
    friends, enemies = [], []
    if isinstance(relationships, dict):
        for name, meta in relationships.items():
            rel = ""
            if isinstance(meta, dict):
                rel = str(meta.get("type") or meta.get("relation") or meta.get("standing") or "").lower()
            elif isinstance(meta, str):
                rel = meta.lower()
            display = meta.get("name", name) if isinstance(meta, dict) else name
            if "enemy" in rel or "hostile" in rel or "rival" in rel:
                enemies.append(str(display))
            elif "friend" in rel or "ally" in rel or "friendly" in rel:
                friends.append(str(display))
    return (
        ", ".join(friends) if friends else "None",
        ", ".join(enemies) if enemies else "None",
    )


# ---------------------------------------------------------------------------
# Public — "what an observer sees". Used by !whois and !profile.
# ---------------------------------------------------------------------------
def build_public_profile(char) -> str:
    _guard_legacy(char)

    name = char.name or "Unknown"
    short_desc = (char.description or "").strip()
    first_line = f"You see **{name}**, {short_desc}." if short_desc else f"You see **{name}**."

    lines = [first_line, ""]
    full_desc = (char.background or "").strip()
    if full_desc:
        lines.append(full_desc)
        lines.append("")

    personality = (char.personality or "").strip()
    if personality:
        lines.append(personality)
        lines.append("")

    friends, enemies = _split_relationships(getattr(char, "relationships", None))
    lines.append(f"**Friends:** {friends}")
    lines.append(f"**Enemies:** {enemies}")
    lines.append(f"**Open to RP:** {format_open_to_rp(char)}")
    return "\n".join(lines).rstrip()


# ---------------------------------------------------------------------------
# Private — "your character sheet". Used by !whoami and !character_sheet.
# ---------------------------------------------------------------------------
def build_private_profile(char) -> str:
    _guard_legacy(char)

    lines = [f"**{_full_name(char)}**", ""]

    classes = ", ".join(f"{c} {lvl}" for c, lvl in char.class_progression.items()) or "None"
    lines.append(f"LV {char.total_level()} ({classes})")
    lines.append(f"Ruleset: {char.ruleset}")
    lines.append("")

    lines.append("**Ability Scores**")
    for label, attr in (("STR", "strength"), ("DEX", "dexterity"), ("CON", "constitution"),
                        ("INT", "intelligence"), ("WIS", "wisdom"), ("CHA", "charisma")):
        lines.append(_format_ability(label, getattr(char, attr)))
    lines.append("")

    lines.append("**Special Abilities**")
    lines.append(", ".join(char.special_abilities) if char.special_abilities else "None")
    lines.append("")

    cur, mx = char.hp
    cur_s = int(round(cur)) if cur is not None else "?"
    mx_s = int(round(mx)) if mx is not None else "?"
    lines.append(f"HP: {cur_s}/{mx_s}")
    if getattr(char, "physical_status", None):
        ps = char.physical_status
        if hasattr(ps, "hunger_state"):
            lines.append(f"Hunger: {ps.hunger_state()}")
        if hasattr(ps, "thirst_state"):
            lines.append(f"Thirst: {ps.thirst_state()}")
    lines.append("")

    if getattr(char, "mental_status", None):
        ms = char.mental_status
        if hasattr(ms, "overall_mood"):
            lines.append(f"Mood: {ms.overall_mood()}")
        lines.append("")

    lines.append("**Equipped Items**")
    equipped = []
    for slot, items in char.body_slots.items():
        for item in items:
            item_name = item.get("name", "Unknown Item") if isinstance(item, dict) else str(item)
            equipped.append(f"- {item_name} ({slot})")
    if equipped:
        lines.extend(equipped[:15])
        if len(equipped) > 15:
            lines.append(f"... and {len(equipped) - 15} more")
    else:
        lines.append("Nothing equipped")
    lines.append("")

    lines.append(f"World: {char.world}")
    lines.append(f"Created: {char.date_created}")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Summary — the one-liner intro that precedes the private profile.
# ---------------------------------------------------------------------------
def build_summary(char) -> str:
    _guard_legacy(char)
    full_name = _full_name(char).title()
    desc = (char.description or "").strip()
    parts = [f"You are **{full_name}**."]
    if desc:
        parts.append("")
        parts.append(desc)
    return "\n".join(parts)