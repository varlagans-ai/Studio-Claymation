"""Turn Indonesian story-action prose into deterministic actor-specific animation cues."""
from __future__ import annotations

import re


GROUP_CUES = ("ketiganya", "keempatnya", "kelimanya", "semuanya", "mereka", "bersama-sama")


def _is_subject_reference(text: str, index: int) -> bool:
    """Whether a character mention begins a clause as its actor, not as an object."""
    prefix = text[:index].rstrip()
    if not prefix or prefix[-1] in ".!?;":
        return True
    lowered = prefix.casefold()
    return any(
        lowered.endswith(connector)
        for connector in ("lalu", "kemudian", "setelah itu", "sementara itu", "akhirnya")
    )


def extract_actor_action(action: str, actor_name: str, character_names: list[str] | tuple[str, ...] = ()) -> str:
    """Keep one actor's text while ending at the next character acting as a subject.

    Character names may first appear as objects (for example, a kitten being approached)
    before they become the subject of the next clause. Only subject references to *other*
    characters end the current actor's clause.
    """
    text = str(action or "").strip()
    target = str(actor_name or "").strip()
    if not text or not target:
        return ""

    target_matches = list(re.finditer(
        r"(?<!\w)" + re.escape(target) + r"(?!\w)",
        text,
        flags=re.IGNORECASE,
    ))
    if not target_matches:
        lowered = text.casefold()
        return text if any(cue in lowered for cue in GROUP_CUES) else ""

    # Start at the first clause where this character is the subject. A prior
    # object mention (e.g. "Kiko approaches Induk") must not steal Kiko's/Mother's
    # later action and accidentally give the object the verb from the earlier clause.
    target_match = next(
        (match for match in target_matches if _is_subject_reference(text, match.start())),
        target_matches[0],
    )
    start = target_match.start()
    stop = len(text)
    for other in character_names:
        other = str(other or "").strip()
        if not other or other.casefold() == target.casefold():
            continue
        search_from = start + len(target)
        while search_from < len(text):
            match = re.search(
                r"(?<!\w)" + re.escape(other) + r"(?!\w)",
                text[search_from:],
                flags=re.IGNORECASE,
            )
            if match is None:
                break
            candidate = search_from + match.start()
            if _is_subject_reference(text, candidate):
                stop = min(stop, candidate)
                break
            search_from = candidate + len(other)
    result = text[start:stop].strip(" \t\r\n,;:-")
    # Do not leave a dangling connector when the next actor starts a new clause.
    result = re.sub(r"\b(?:lalu|kemudian|setelah itu|sementara itu|akhirnya)\s*$", "", result, flags=re.IGNORECASE)
    return result.strip(" \t\r\n,;:-")


def _has(text: str, *terms: str) -> bool:
    return any(term in text for term in terms)


def classify_action(action: str) -> dict[str, bool]:
    """Classify basic movement, gesture, attention and emotion cues."""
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
    lower_head = _has(text, "merendahkan kepala", "menundukkan kepala", "menurunkan kepala", "lowers head", "lower head")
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
        "lower_head": lower_head,
        "curious": curious,
        "happy": happy,
        "sad": sad,
        "surprised": surprised,
        "meow": meow,
        "ear_raise": ear_raise,
    }
