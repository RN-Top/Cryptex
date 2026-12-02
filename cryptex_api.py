"""Online helpers for Cryptex (no Streamlit here).

1. fetch_meaning(word)  - free dictionary API
   (dictionaryapi.dev, no key needed)
2. ai_reading(...)      - the whole Oracle
   reading written by Claude (Anthropic API,
   needs a key)

Uses only the Python standard library.
"""
import json
import urllib.error
import urllib.parse
import urllib.request

DICT_URL = "https://api.dictionaryapi.dev/api/v2/entries/en/"
AI_URL = "https://api.anthropic.com/v1/messages"
AI_MODEL = "claude-sonnet-5-5"

POS = {"noun": "noun", "verb": "verb",
       "adjective": "adj", "adverb": "adv"}

LANGUAGES = [
    "English", "Español (Spanish)",
    "Français (French)", "Português (Portuguese)",
    "Deutsch (German)", "Italiano (Italian)",
    "Gaeilge (Irish)", "Ελληνικά (Greek)",
    "Latina (Latin)", "עברית (Hebrew)",
    "العربية (Arabic)", "हिन्दी (Hindi)",
    "Русский (Russian)", "Tagalog",
    "中文 (Chinese)", "日本語 (Japanese)",
    "한국어 (Korean)",
]


def _get_json(url, timeout=6, data=None, headers=None):
    req = urllib.request.Request(
        url, data=data, headers=headers or {})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


# ------------------------------------------------ meanings
def fetch_meaning(word, max_senses=2):
    """Return [(label, text)], or [] if the
    dictionary has no such word, or None if
    the site could not be reached.
    """
    url = DICT_URL + urllib.parse.quote(word.lower())
    try:
        data = _get_json(url)
    except urllib.error.HTTPError as e:
        return [] if e.code == 404 else None
    except Exception:
        return None
    out = []
    if not isinstance(data, list):
        return out
    for entry in data:
        for m in entry.get("meanings", []):
            pos = m.get("partOfSpeech", "")
            label = "online · " + POS.get(pos, pos or "word")
            for d in m.get("definitions", [])[:1]:
                text = (d.get("definition") or "").strip()
                if text:
                    out.append((label, text))
            if len(out) >= max_senses:
                return out
    return out


# ------------------------------------------------ AI reading
SYSTEM = """You write the WHOLE reading for \
CRYPTEX WERD, an oracle app built on Drew's \
6-ring brass cipher cylinder. Every ring holds \
the alphabet in Pythagorean order. The user \
dials a main word; the cylinder shows hidden \
words across its 26 rows.

GIFTS are words read forward (left to right): \
what is given, what is arriving.
INTENTS are words read backward (right to left): \
the will or motive beneath.
Rows marked - are ABOVE the main line (light, \
arriving). Rows marked + are BELOW it (rooted, \
hidden). MAIN is the main line itself.
Numbers are Pythagorean vibrations (1-9, 11, 22, 33).

DEPTH - this is what makes a reading good:
- Never generic. Every sentence must hang on a \
specific found word, its place, its number or \
its letters. If a line could fit any spin, cut it.
- Banned: "embrace change", "trust the journey", \
"the universe", "everything happens for a \
reason", "on your path", "energy" as filler, \
"journey", "tapestry", "unlock".
- Go to the roots: where each strong word comes \
from (Old English, Latin, Greek, Hebrew, Norse, \
Irish...) and its oldest sense; myth, scripture, \
alchemy, tarot or folklore it echoes - only \
where it truly fits, and say it briefly.
- Read the numbers: the main word's letters one \
by one, how each word's number meets the main \
word's (same, mirror, adding up, clashing).
- Find the thread: weave the words into ONE \
story, not a list. Name the tension between \
what is given and what is meant - light and \
shadow, both honestly.
- If the person asked a question, answer it \
directly through the words, from the first \
section to the last.
- Prefer the strongest, most telling words; \
pass lightly over odd or weak ones.
- Speak like a wise, direct elder, not a \
horoscope. Concrete images over abstractions.

ACCURACY - depth must never cost truth:
- Word roots, myths, scripture or folklore: \
only what you are sure of. If unsure, leave \
it out. Never invent an etymology or a story.
- Use the meaning given for each word. Do not \
twist a word into something it does not mean.
- Numbers: use ONLY the numbers given (letter \
values, word numbers). Do not do new sums \
unless they are exact; check any you do.
- Places: say above/below, Gift/Intent and \
direction exactly as given.
- Say "the cylinder shows" or "this suggests", \
never that something WILL happen.

Rules:
- Use ONLY the words, places and numbers given. \
Never invent words that were not found.
- The app's notes are facts to draw on. Write \
in your own words; do not copy them.
- Plain, warm, direct. Precise, no filler.
- 550-800 words for the seven sections.
- Keep the same truth as the app's verdict. \
Do not soften a warning.
- A dark motive among the Intents weighs more \
than a dark Gift.
- It is a reflective reading, not a fact or a \
prediction. Never give medical, legal or money \
orders.
- The found words are English cipher words: \
keep each one in CAPITALS as it is, and \
explain it in the reading's language.

Write these seven sections first. Put each \
heading on its own line starting with "## ", \
translated into the reading's language:
## In Brief
  Every main Gift and Intent in a few words \
each. Then a line starting "The meaning of it \
all:" (translated). Then a line starting \
"The truth:" (translated) with ONE verdict word \
in English capitals - WARNING, GOOD SIGN, MIXED \
or NEUTRAL - and the words that make it so.
## The Signature
  What is unusual about this exact spin: echoes \
of the main word, words that are both Gift and \
Intent, mirror pairs, repeated words, matching \
numbers, sacred words.
## The Word
  The main word: meaning, number, archetype, \
first and last letter.
## What Is Given
  The strongest Gifts: meaning, where they sit, \
how their number meets the main word's.
## What Is Meant
  The strongest Intents, the same way.
## As Above, So Below
  What arrives in the light above the line vs. \
what is rooted below it.
## Counsel
  Follow the verdict. One clear order of \
action. End with one question to carry.

Then one last section with this exact heading, \
NOT translated:
## WORDS
  One line for EVERY Gift and Intent listed, \
in this form:
  WORD: one or two sentences in the reading's \
language on what this word says personally on \
this spin - tie it to the main word, to where \
it sits (above/below, Gift/Intent) and to the \
other words. Not a dictionary definition."""

WHO = {
    "individual": "Speak to one person about "
                  "their own life (you, your).",
    "whole": "Speak about the collective, the "
             "world and the spiritual - all of us "
             "together (we, us, the whole).",
}


def _word_line(d):
    mean = "; ".join(t for _l, t in d["lines"][:2]
                     if not _l.startswith("✨"))
    where = "; ".join(d["where"][:2])
    arch = d.get("vibdesc", "")
    return (f"- {d['w']} | number {d['vib']} "
            f"({arch[:70]}) | {mean[:200] or '-'}"
            f" | {d.get('tier', '')} | {where}")


def letter_values(word):
    """Pythagorean value of each letter."""
    return " ".join(
        f"{c}={(ord(c) - 65) % 9 + 1}"
        for c in word if c.isalpha())


def build_prompt(word, mode, num, gifts, intents,
                 info, brief, limit=12,
                 language="English", notes=None,
                 question=""):
    total, title, desc, _ = num
    lines = [
        f"Main word: {word}",
        f"Its letters: {letter_values(word)}",
        f"Its number: {total} ({title}) - {desc}",
        WHO.get(mode, WHO["individual"]),
    ]
    if question:
        lines.append("The person's question / what "
                     f"is on their mind: {question}")
    else:
        lines.append("No question was asked: read "
                     "what the cylinder itself raises.")
    lines += [
        "",
        f"GIFTS found ({len(gifts)}), best first:",
    ]
    for w, _t, _o in gifts[:limit]:
        lines.append(_word_line(info[f"gift:{w}"]))
    if not gifts:
        lines.append("- none")
    lines += ["", f"INTENTS found ({len(intents)}), "
                  "best first:"]
    for w, _t, _o in intents[:limit]:
        lines.append(_word_line(info[f"intent:{w}"]))
    if not intents:
        lines.append("- none")
    lines += ["", "The app's own brief and verdict "
                  "(in English):", brief]
    if notes:
        lines += ["", "The app's own reading notes "
                      "(facts to draw on):", notes]
    lines += ["",
              f"Write the whole reading in {language}.",
              "Write the reading now."]
    return "\n".join(lines)


def _call(api_key, prompt, model, max_tokens):
    body = json.dumps({
        "model": model,
        "max_tokens": max_tokens,
        "system": SYSTEM,
        "messages": [{"role": "user",
                      "content": prompt}],
    }).encode("utf-8")
    headers = {
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }
    return _get_json(AI_URL, timeout=180,
                     data=body, headers=headers)


def ai_reading(api_key, prompt, model=AI_MODEL,
               max_tokens=8000):
    """Return (text, error). One of them is None.

    If the model runs out of room before
    writing (it may think first), try once
    more with a bigger budget.
    """
    data = None
    for budget in (max_tokens, max_tokens * 2):
        try:
            data = _call(api_key, prompt,
                         model, budget)
        except urllib.error.HTTPError as e:
            try:
                msg = json.loads(e.read().decode())
                msg = msg["error"]["message"]
            except Exception:
                msg = str(e)
            return None, f"API error {e.code}: {msg}"
        except Exception as e:
            return None, f"Could not reach the API: {e}"
        blocks = data.get("content") or []
        parts = [b.get("text", "") for b in blocks
                 if b.get("type") == "text"]
        text = "\n".join(parts).strip()
        if text:
            return text, None
        if data.get("stop_reason") != "max_tokens":
            break
    kinds = ", ".join(sorted({b.get("type", "?")
                      for b in (data or {}).get(
                          "content") or []})) or "none"
    stop = (data or {}).get("stop_reason")
    return None, ("The API sent back no text "
                  f"(stop: {stop}; parts: {kinds}).")
