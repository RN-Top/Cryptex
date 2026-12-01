"""Streamlit parts for the online features.

Secrets (Streamlit Cloud -> app -> Settings ->
Secrets), all optional:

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


# ------------------------------------------------ AI
def _render(text):
    out, body = [], []
    head = None

    def flush():
        if head is None and not body:
            return
        ps = "".join(f"<p dir='auto'>{html.escape(p)}</p>"
                     for p in body if p)
        h = html.escape(head or "")
        out.append(
            "<div class='rsec'><div class='rhead'>"
            f"<span class='rnum'>AI</span>"
            f"<span dir='auto'>{h}</span>"
            f"</div>{ps}</div>")

    for line in text.splitlines():
        line = line.strip()
        h2 = HASH.match(line)
        if h2:
            flush()
            head = h2.group(1).replace("**", "")
            head = head.strip().rstrip(":").strip()
            body = []
            continue
        line = line.lstrip("#").strip()
        m = HEAD.match(line)
        if m:
            flush()
            head = m.group(1).title()
            body = [m.group(2)] if m.group(2) else []
        elif line:
            body.append(line.replace("**", ""))
    flush()
    return "".join(out)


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


def ai_panel(word, mode, offsets, active_len,
             num, gifts, intents, info, brief):
    """Show the AI reading box.

    Returns the AI text for this spin,
    or None if there isn't one.
    """
    ss = st.session_state
    ss.setdefault("ai_cache", {})
    ss.setdefault("ai_count", 0)

    st.markdown("### ✨ AI reading")
    key = secret("ANTHROPIC_API_KEY")
    lang = st.selectbox(
        "Language", A.LANGUAGES, key="ai_lang",
        help="The AI writes the whole reading "
             "in this language.")
    spin = (word, tuple(offsets), active_len,
            mode, lang)
    text = ss.ai_cache.get(spin)
    if not key:
        st.caption(
            "Off. Add ANTHROPIC_API_KEY to the "
            "app's Secrets to turn it on.")
        return None
    if text:
        st.markdown(_render(text),
                    unsafe_allow_html=True)
        st.caption("Written by Claude from this "
                   "exact spin's words.")
        return text
    if not _unlocked(secret("AI_PASSCODE")):
        return None

    limit = int(secret("AI_LIMIT", 10))
    left = limit - ss.ai_count
    st.caption(
        "Claude writes a fresh reading from "
        f"this spin's words. {left} left "
        "this visit.")
    if left <= 0:
        return None
    if not st.button("✨  WRITE AI READING",
                     use_container_width=True):
        return None

    prompt = A.build_prompt(
        word, mode, num, gifts, intents,
        info, brief, language=lang)
    model = secret("AI_MODEL", A.AI_MODEL)
    with st.spinner("The oracle is writing…"):
        text, err = A.ai_reading(
            key, prompt, model=model)
    if err:
        st.error(err)
        return None
    ss.ai_count += 1
    ss.ai_cache[spin] = text
    st.markdown(_render(text),
                unsafe_allow_html=True)
    return text
