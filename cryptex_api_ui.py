"""Streamlit parts for the online features.

Secrets (Streamlit Cloud -> app -> Settings ->
Secrets). Only the key is needed:

ANTHROPIC_API_KEY = "sk-ant-..."
AI_PASSCODE = "something only you know"
AI_LIMIT = 10        # AI readings per visit
AI_MODEL = "claude-sonnet-5-5"
"""
import html
import re

import streamlit as st

import cryptex_api as A

HEAD = re.compile(r"^\**([A-Z ,']{3,40}):\**\s*(.*)$")
HASH = re.compile(r"^#{1,4}\s*(.+?)\s*:?\s*$")
WORDLINE = re.compile(
    r"^[-*•\s]*\**([A-Z]{2,6})\**\s*[:—–-]+\s*(.+)$")
VERDICTS = (("WARNING", "warn"), ("GOOD SIGN", "good"),
            ("MIXED", "mixed"), ("NEUTRAL", "mixed"))


def secret(name, default=None):
    try:
        return st.secrets.get(name, default)
    except Exception:  # no secrets file at all
        return default


# ------------------------------------------------ meanings
@st.cache_data(ttl=7 * 24 * 3600,
               show_spinner=False)
def cached_meaning(word):
    found = A.fetch_meaning(word)
    if found is None:
        # errors are not cached: try again later
        raise ConnectionError(word)
    return found


def fill_missing(info, on=True, limit=15):
    """Look up words with no meaning online.

    Changes info in place and returns it.
    Only the first `limit` missing words, so
    a big spin stays fast.
    """
    if not on:
        return info
    missing = [k for k, d in info.items()
               if not d["lines"]]
    for key in missing[:limit]:
        d = info[key]
        try:
            found = cached_meaning(d["w"])
        except ConnectionError:
            break  # site down: stop trying now
        if found:
            d["lines"] = [list(x) for x in found]
    return info


# ------------------------------------------------ parse
def sections(text):
    """AI text -> [(heading, [paragraphs])]."""
    out, head, body = [], None, []

    def flush():
        if head is not None or body:
            out.append((head or "", body))

    for line in text.splitlines():
        line = line.strip()
        h2 = HASH.match(line)
        if h2:
            flush()
            head = h2.group(1).replace("**", "")
            head = head.strip().rstrip(":").strip()
            body = []
            continue
        in_words = (head or "").upper() == "WORDS"
        m = None if in_words else HEAD.match(line)
        if m:
            flush()
            head = m.group(1).title()
            body = [m.group(2)] if m.group(2) else []
        elif line:
            body.append(line if in_words
                        else line.replace("**", ""))
    flush()
    return [(h, b) for h, b in out if b]


def split_words(secs):
    """Pull the WORDS section out.

    Returns (reading sections, {WORD: note}).
    """
    notes, keep = {}, []
    for h, b in secs:
        if h.strip().upper() == "WORDS":
            for p in b:
                m = WORDLINE.match(p)
                if m:
                    notes[m.group(1)] = m.group(
                        2).replace("**", "").strip()
        else:
            keep.append((h, b))
    return keep, notes


def add_notes(info, notes, mode):
    """Put the AI's personal note first in
    every word card and pop-up."""
    label = "✨ for us" if mode == "whole" \
        else "✨ for you"
    for d in info.values():
        n = notes.get(d["w"])
        if n:
            d["lines"] = [[label, n]] + [
                x for x in d["lines"]
                if x[0] != label]
    return info


# ------------------------------------------------ show
def _verdict(t):
    for word, cls in VERDICTS:
        if word in t:
            return t.replace(
                word, f"<span class='{cls}'>"
                      f"{word}</span>", 1)
    return t


def show(secs, mode):
    """Draw the AI reading like the app's own."""
    if not secs:
        return
    who = "FOR THE WHOLE" if mode == "whole" \
        else "FOR YOU"
    head, paras = secs[0]
    ps = []
    for i, p in enumerate(paras):
        cls = " class='truth'" if i else ""
        ps.append(f"<p dir='auto'{cls}>"
                  f"{_verdict(html.escape(p))}</p>")
    st.markdown(
        "<div class='condensed'><div class='ch'>"
        f"✦ {html.escape(head.upper())} · {who}"
        f"</div>{''.join(ps)}</div>",
        unsafe_allow_html=True)
    for i, (h, b) in enumerate(secs[1:]):
        body = "".join(
            f"<p dir='auto'>{html.escape(p)}</p>"
            for p in b)
        st.markdown(
            "<div class='rsec'><div class='rhead'>"
            f"<span class='rnum'>{i + 1:02d}</span>"
            f"<span dir='auto'>{html.escape(h)}"
            f"</span></div>{body}</div>",
            unsafe_allow_html=True)


# ------------------------------------------------ AI
def _unlocked(code):
    if not code:
        return True
    ss = st.session_state
    if ss.get("ai_ok"):
        return True
    typed = st.text_input(
        "Passcode for AI readings",
        type="password", key="ai_code")
    if typed and typed == str(code):
        ss.ai_ok = True
        return True
    if typed:
        st.caption("That passcode is not right.")
    return False


def language_picker():
    """Shown next to Individual / The Whole."""
    if not secret("ANTHROPIC_API_KEY"):
        return
    st.text_input(
        "Your question (optional)",
        key="ai_question", max_chars=300,
        placeholder="What do you want to ask "
                    "the cylinder?",
        help="The AI reads the words against "
             "your question. Press Enter.")
    st.selectbox(
        "Reading language", A.LANGUAGES,
        key="ai_lang",
        help="The AI writes the whole reading, "
             "and its word notes, in this "
             "language.")


def ai_reading(word, mode, offsets, active_len,
               num, gifts, intents, info, brief,
               notes=None):
    """Language picker + the AI writer.

    Writes on its own after Random Spin or
    Align Word (app sets ss.ai_auto), and when
    you switch language or Individual/Whole
    on a spin that already has an AI reading.
    Returns the raw AI text, or None.
    Use sections() and split_words() on it.
    """
    ss = st.session_state
    ss.setdefault("ai_cache", {})
    ss.setdefault("ai_count", 0)
    key = secret("ANTHROPIC_API_KEY")
    if not key:
        return None

    lang = st.session_state.get(
        "ai_lang", A.LANGUAGES[0])
    q = (ss.get("ai_question") or "").strip()
    base = (word, tuple(offsets), active_len)
    spin = base + (mode, lang, q)
    if q and q != ss.get("ai_last_q"):
        ss.ai_want = base  # new question: rewrite
    ss.ai_last_q = q
    if spin in ss.ai_cache:
        return ss.ai_cache[spin]

    if ss.pop("ai_auto", False):
        ss.ai_want = base
    seen = any(k[:3] == base for k in ss.ai_cache)
    auto = ss.get("ai_want") == base or seen

    if not _unlocked(secret("AI_PASSCODE")):
        return None
    left = int(secret("AI_LIMIT", 10)) - ss.ai_count
    if left <= 0:
        st.caption("No AI readings left this visit "
                   "- showing the app's own reading.")
        return None
    if not auto:
        st.caption("Random Spin or Align Word and "
                   "the AI writes the reading. "
                   f"{left} left this visit.")
        if not st.button("✨  WRITE AI READING",
                         use_container_width=True):
            return None

    ss.ai_want = None  # one try per spin
    prompt = A.build_prompt(
        word, mode, num, gifts, intents, info,
        brief, language=lang, notes=notes,
        question=q)
    model = secret("AI_MODEL", A.AI_MODEL)
    with st.spinner("The oracle is writing…"):
        text, err = A.ai_reading(
            key, prompt, model=model)
    if err:
        st.error(err + " Showing the app's own "
                 "reading instead.")
        return None
    if not split_words(sections(text))[0]:
        st.error("The AI reading came back empty. "
                 "Showing the app's own reading.")
        return None
    ss.ai_count += 1
    ss.ai_cache[spin] = text
    return text
