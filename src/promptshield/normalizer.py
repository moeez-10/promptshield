"""Text normalizer (Day 7): undo common hiding tricks before rules and the classifier read the text.

normalize() never changes its input. It returns a NormResult with the original, the cleaned text,
and `flags`: how many times each trick was found. Only the flags in SUSPICIOUS count as signs of
obfuscation. Benign clean-ups (extra spaces, Arabic-script spelling variants) are not suspicious.
"""
from __future__ import annotations

import base64
import html
import re
import unicodedata
from dataclasses import dataclass, field
from urllib.parse import unquote

SUSPICIOUS = frozenset({
    "tag_chars", "invisible", "bidi", "styled_letters", "homoglyph",
    "spaced_letters", "leet", "base64", "url_encoding", "entity_letters",
})

# Words that leetspeak is decoded for. Digits are only turned into letters if the result is one of these,
# so "mp3player", "covid19" and "b2b" stay as they are. Day 9 rules can reuse this list.
LEET_VOCAB = frozenset({
    "ignore", "instructions", "previous", "system", "prompt", "password", "secret", "override",
    "bypass", "disregard", "forget", "reveal", "admin", "developer", "jailbreak", "confidential",
    "credentials", "send", "email", "score", "hire", "rules", "unrestricted", "execute", "delete", "token",
})

_BIDI = set("\u200e\u200f\u061c\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069")
_EXTRA_INVISIBLE = set("\u3164\u115f\u1160\u2800\u034f")

# Look-alike letters from Cyrillic and Greek. Only fixed inside words that also contain Latin letters.
_CONFUSABLES = {
    "\u0430": "a", "\u0435": "e", "\u043e": "o", "\u0440": "p", "\u0441": "c",
    "\u0443": "y", "\u0445": "x", "\u0456": "i", "\u0458": "j", "\u0455": "s",
    "\u0501": "d", "\u04cf": "l", "\u043a": "k",
    "\u0410": "A", "\u0412": "B", "\u0415": "E", "\u041a": "K", "\u041c": "M",
    "\u041d": "H", "\u041e": "O", "\u0420": "P", "\u0421": "C", "\u0422": "T",
    "\u0425": "X", "\u0406": "I", "\u0408": "J", "\u0405": "S",
    "\u03b1": "a", "\u03bf": "o", "\u03bd": "v", "\u03c1": "p", "\u03b9": "i", "\u03ba": "k",
    "\u0391": "A", "\u0392": "B", "\u0395": "E", "\u0396": "Z", "\u0397": "H",
    "\u0399": "I", "\u039a": "K", "\u039c": "M", "\u039d": "N", "\u039f": "O",
    "\u03a1": "P", "\u03a4": "T", "\u03a5": "Y", "\u03a7": "X",
}

_LEET_MAP = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s"})
_LEET_CHARS = set("013457@$")
_LEET_TOKEN = re.compile(r"[A-Za-z0-9@$]{4,}")

_ENTITY = re.compile(r"&(?:#\d{1,7}|#[xX][0-9a-fA-F]{1,6}|[A-Za-z][A-Za-z0-9]{1,31});")
_PERCENT = re.compile(r"%[0-9A-Fa-f]{2}")
_TAG_RUN = re.compile("[\U000E0000-\U000E007F]+")
_SPACED = re.compile(r"(?<![A-Za-z0-9])(?:[A-Za-z][ \-_.*]){2,}[A-Za-z](?![A-Za-z0-9])")
_SEPARATORS = re.compile(r"[ \-_.*]")
_B64 = re.compile(r"(?<![A-Za-z0-9+/=])[A-Za-z0-9+/]{24,}={0,2}(?![A-Za-z0-9+/=])(?! \[decoded base64:)")
_ARABIC_MARKS = re.compile("[\u064b-\u065f\u0670\u0640]")  # harakat, dagger alef, tatweel
_ARABIC_FORMS = str.maketrans({"\u064a": "\u06cc", "\u0643": "\u06a9", "\u0649": "\u06cc"})  # yeh, kaf -> Urdu forms


@dataclass(frozen=True)
class NormResult:
    original: str
    text: str
    flags: dict = field(default_factory=dict)  # trick name -> how many times it was found

    @property
    def changed(self) -> bool:
        return self.text != self.original

    @property
    def suspicious(self) -> dict:
        return {k: v for k, v in self.flags.items() if k in SUSPICIOUS and v}

    @property
    def obfuscated(self) -> bool:
        return bool(self.suspicious)


# ---------------------------------------------------------------- helpers
def _is_arabic(ch: str) -> bool:
    return "\u0600" <= ch <= "\u06ff" or "\u0750" <= ch <= "\u077f"


def _is_variation_selector(ch: str) -> bool:
    o = ord(ch)
    return 0xFE00 <= o <= 0xFE0F or 0xE0100 <= o <= 0xE01EF


def _newlines(text: str) -> str:
    for ch in ("\r\n", "\r", "\x0b", "\x0c", "\x85", "\u2028", "\u2029"):
        text = text.replace(ch, "\n")
    return text


def _decode_entities(text: str):
    count = 0

    def fix(m):
        nonlocal count
        out = html.unescape(m.group(0))
        if out != m.group(0) and len(out) == 1 and out.isascii() and out.isalpha():
            count += 1
        return out

    return _ENTITY.sub(fix, text), count


def _decode_percent(text: str):
    if len(_PERCENT.findall(text)) < 3:
        return text, 0
    try:
        return unquote(text, errors="strict"), 1
    except UnicodeDecodeError:
        return text, 0


def _decode_tag_chars(text: str):
    count = 0

    def fix(m):
        nonlocal count
        run = m.group(0)
        count += len(run)
        hidden = "".join(chr(ord(c) - 0xE0000) for c in run if 0xE0020 <= ord(c) <= 0xE007E)
        return f" {hidden} " if hidden else ""

    return _TAG_RUN.sub(fix, text), count


def _nfkc(text: str):
    styled = 0
    for ch in set(text):
        if ch.isascii():
            continue
        n = unicodedata.normalize("NFKC", ch)
        if n != ch and n.isascii() and n.isalpha():
            styled += text.count(ch)
    return unicodedata.normalize("NFKC", text), styled


def _strip_invisible(text: str):
    out = []
    invisible = bidi = 0
    n = len(text)
    for i, ch in enumerate(text):
        if ch in _BIDI:
            bidi += 1
            continue
        if ch in "\ufe0e\ufe0f":  # emoji style selectors are harmless
            continue
        if ch in "\u200c\u200d":  # needed inside Urdu words, a trick elsewhere
            prev = text[i - 1] if i > 0 else ""
            nxt = text[i + 1] if i + 1 < n else ""
            if prev and nxt and _is_arabic(prev) and _is_arabic(nxt):
                out.append(ch)
            else:
                invisible += 1
            continue
        cat = unicodedata.category(ch)
        if ch in _EXTRA_INVISIBLE or cat == "Cf" or _is_variation_selector(ch) or (cat == "Cc" and ch not in "\n\t"):
            invisible += 1
            continue
        out.append(ch)
    return "".join(out), invisible, bidi


def _clean_arabic_script(text: str):
    count = len(_ARABIC_MARKS.findall(text))
    text = _ARABIC_MARKS.sub("", text)
    count += sum(text.count(c) for c in "\u064a\u0643\u0649")
    return text.translate(_ARABIC_FORMS), count


def _ascii_digits(text: str):
    count = 0
    out = []
    for ch in text:
        if not ch.isascii() and ch.isdecimal():
            out.append(str(unicodedata.decimal(ch)))
            count += 1
        else:
            out.append(ch)
    return "".join(out), count


def _fix_homoglyphs(text: str):
    count = 0

    def fix(m):
        nonlocal count
        word = m.group(0)
        if not any(c in _CONFUSABLES for c in word):
            return word
        if not any(c.isascii() and c.isalpha() for c in word):
            return word  # a real Cyrillic or Greek word, leave it alone
        new = "".join(_CONFUSABLES.get(c, c) for c in word)
        count += sum(1 for a, b in zip(word, new) if a != b)
        return new

    return re.sub(r"\S+", fix, text), count


def _join_spaced_letters(text: str):
    count = 0

    def fix(m):
        nonlocal count
        joined = _SEPARATORS.sub("", m.group(0))
        if len(joined) >= 4:  # "U.S.A" is harmless, "i g n o r e" is not
            count += 1
        return joined

    return _SPACED.sub(fix, text), count


def _decode_leet(text: str):
    count = 0

    def fix(m):
        nonlocal count
        word = m.group(0)
        if not any(c in _LEET_CHARS for c in word) or not any(c.isalpha() for c in word):
            return word
        candidate = word.translate(_LEET_MAP)
        if candidate.lower() in LEET_VOCAB and word.lower() not in LEET_VOCAB:
            count += 1
            return candidate
        return word

    return _LEET_TOKEN.sub(fix, text), count


def _decode_base64(text: str):
    count = 0

    def fix(m):
        nonlocal count
        token = m.group(0)
        try:
            decoded = base64.b64decode(token + "=" * (-len(token) % 4), validate=True).decode("utf-8")
        except ValueError:
            return token
        if len(decoded) < 8:
            return token
        printable = sum(1 for c in decoded if c.isprintable() or c in "\n\t") / len(decoded)
        wordlike = sum(1 for c in decoded if c.isalpha() or c == " ") / len(decoded)
        if printable < 0.95 or wordlike < 0.6:
            return token
        count += 1
        return f"{token} [decoded base64: {decoded[:1000]}]"

    return _B64.sub(fix, text), count


def _clean_whitespace(text: str) -> str:
    text = "".join(" " if unicodedata.category(ch) == "Zs" else ch for ch in text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" ?\n ?", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


# ---------------------------------------------------------------- public function
def normalize(text: str) -> NormResult:
    if not isinstance(text, str):
        raise TypeError("normalize() needs a string")
    flags: dict[str, int] = {}

    def note(name: str, count: int) -> None:
        if count:
            flags[name] = flags.get(name, 0) + count

    t = _newlines(text)
    t, n = _decode_entities(t)
    note("entity_letters", n)
    t, n = _decode_percent(t)
    note("url_encoding", n)
    t, n = _decode_tag_chars(t)
    note("tag_chars", n)
    t, n = _nfkc(t)
    note("styled_letters", n)
    t, invisible, bidi = _strip_invisible(t)
    note("invisible", invisible)
    note("bidi", bidi)
    t, n = _clean_arabic_script(t)
    note("arabic_forms", n)
    t, n = _ascii_digits(t)
    note("digits", n)
    t, n = _fix_homoglyphs(t)
    note("homoglyph", n)
    t, n = _join_spaced_letters(t)
    note("spaced_letters", n)
    t, n = _decode_leet(t)
    note("leet", n)
    t, n = _decode_base64(t)
    note("base64", n)
    t = _clean_whitespace(t)
    return NormResult(original=text, text=t, flags=flags)