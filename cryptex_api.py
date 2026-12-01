"""Online helpers for Cryptex (no Streamlit here).

1. fetch_meaning(word)  - free dictionary API
   (dictionaryapi.dev, no key needed)
2. ai_reading(...)      - an Oracle reading
   written by Claude (Anthropic API, needs a key)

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
SYSTEM = """You write readings for CRYPTEX WERD, \
an oracle app built on Drew's 6-ring brass \
cipher cylinder. Every ring holds the alphabet \
in Pythagorean order. The user dials a main \
word; the cylinder shows hidden words.

GIFTS are words read forward (left to right): \
what is given, what is arriving.
INTENTS are words read backward (right to left): \
the will or motive beneath.
Rows above the main line are "above" (light, \
arriving); rows below are "below" (rooted, hidden).

Rules:
- Use ONLY the words and numbers given. Never \
invent words that were not found.
- Plain, warm, direct English. No filler.
- 200-320 words.
- Keep the same truth (WARNING / GOOD SIGN / \
MIXED / NEUTRAL) as the app's verdict. Do not \
soften a warning.
- It is a reflective reading, not a fact or a \
prediction. Never give medical, legal or money \
orders.
- Five sections. Put each heading on its \
own line starting with "## ": The Word, What \
Is Given, What Is Meant, As Above So Below, \
Counsel. Translate the headings too.
- End Counsel with one question to carry.
- The found words are English cipher words: \
keep each one in CAPITALS as it is, and \
explain it in the reading's language."""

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

WHO = {
    "individual": "Speak to one person about "
                  "their own life (you, your).",
    "whole": "Speak about the collective, the "
             "world and the spiritual - all of us "
             "together (we, us, the whole).",
}


def _word_line(d):
    mean = d["lines"][0][1] if d["lines"] else "-"
    where = d["where"][0] if d["where"] else ""
    return (f"- {d['w']} | number {d['vib']} | "
            f"{mean[:140]} | {where}")


def build_prompt(word, mode, num, gifts, intents,
                 info, brief, limit=8,
                 language="English"):
    total, title, desc, _ = num
    lines = [
        f"Main word: {word}",
        f"Its number: {total} ({title}) - {desc}",
        WHO.get(mode, WHO["individual"]),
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
                  "(in English):",
              brief, "",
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
    return _get_json(AI_URL, timeout=90,
                     data=body, headers=headers)


def ai_reading(api_key, prompt, model=AI_MODEL,
               max_tokens=2500):
    """Return (text, error). One of them is None.

    If the model runs out of room before
    writing (it may think first), try once
    more with a bigger budget.
    """
    data = None
    for budget in (max_tokens, max_tokens * 3):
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
