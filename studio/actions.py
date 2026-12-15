"""Turn Indonesian story-action prose into deterministic actor-specific animation cues."""
from __future__ import annotations

import re


GROUP_CUES = ("ketiganya", "keempatnya", "semuanya", "mereka", "bersama-sama")


def extract_actor_action(action: str, actor_name: str, character_names: list[str] | tuple[str, ...] = ()) -> str:
    """Return the clause beginning at this actor's name, ending at the next actor's name.

    Group-only prose is shared by all active actors. This avoids the old fixed-length
    substring that could accidentally assign the next character's action to this actor.
    """
    text = str(action or "").strip()
    target = str(actor_name or "").strip()
    if not text or not target:
        return ""

    target_match = re.search(r"(?<!\w)" + re.escape(target) + r"(?!\w)", text, flags=re.IGNORECASE)
    if target_match is None:
        lowered = text.casefold()
        return text if any(cue in lowered for cue in GROUP_CUES) else ""

    start = target_match.start()
    stop = len(text)
    for other in character_names:
        other = str(other or "").strip()
        if not other or other.casefold() == target.casefold():
            continue
        match = re.search(
            r"(?<!\w)" + re.escape(other) + r"(?!\w)",
            text[start + len(target):],
            flags=re.IGNORECASE,
        )
        if match is not None:
            candidate = start + len(target) + match.start()
            stop = min(stop, candidate)
    return text[start:stop].strip(" \t\r\n,;:-")


def _has(text: str, *terms: str) -> bool:
    return any(term in text for term in terms)


def classify_action(action: str) -> dict[str, bool]:
    """Classify Indonesian/English action and emotion cues for a single character."""
    text = str(action or "").casefold()
    ear_action = _has(text, "telinga", "kuping", "ears")
    ear_raise = ear_action and _has(text, "mengangkat", "menegakkan", "berdiri tegak", "perks")
    walk = _has(
        text, "berjalan", "melangkah", "mendekat", "mendekati", "maju",
        "keluar perlahan", "keluar", "mengintip", "berlari", "lari kecil",
        "walking", "walks", "approaches", "runs",
    )
    retreat = _has(text, "mundur", "menjauh", "berbalik pergi", "retreat", "backs away")
    turn = _has(text, "menoleh", "melihat", "menatap", "memandang", "mengamati", "look", "turns")
    listen = _has(text, "mendengar", "mendengarkan", "suara", "listens", "hears")
    wave = _has(text, "melambai", "melambaikan", "menyapa", "dadah", "waving", "waves")
    point = _has(text, "menunjuk", "menunjukkan", "pointing", "points")
    reach = _has(
        text, "menyingkap", "mengangkat", "mengambil", "membantu", "menolong",
        "menyentuh", "meraih", "memegang", "merapikan", "reaching", "reaches",
    ) and not ear_action
    crouch = _has(text, "berjongkok", "menunduk", "jongkok", "membungkuk", "mengendap", "crouches", "bends")
    curious = _has(text, "penasaran", "ingin tahu", "mengintip", "heran", "curious")
    happy = _has(text, "tersenyum", "senang", "gembira", "tertawa", "lega", "bahagia", "smiles", "laughs", "happy")
    sad = _has(text, "takut", "khawatir", "sedih", "cemas", "menangis", "crying", "sad", "afraid")
    surprised = _has(text, "terkejut", "kaget", "terperanjat", "surprised", "startled")
    meow = _has(text, "mengeong", "meong", "miaw", "meows", "meowing")
    return {
        "walk": walk,
        "retreat": retreat,
        "turn": turn,
        "listen": listen,
        "wave": wave,
        "point": point,
        "reach": reach,
        "crouch": crouch,
        "curious": curious,
        "happy": happy,
        "sad": sad,
        "surprised": surprised,
        "meow": meow,
        "ear_raise": ear_raise,
    }
