"""Language-aware (EN/FR) tokenisation helpers shared by BM25, the hashing embedder, reranker and verifier."""
import re
import unicodedata

EN_STOP = set("""a an the of and or to in on at by for with from as is are was were be been being it its this that these
those what which who whom how why when where do does did can could should would will may might must i you we they he she
them our your their my me us there here than then so if about into over after before between per also any all each other
such only""".split())
FR_STOP = set("""le la les un une des du de d l et ou à a au aux en dans sur par pour avec sans est sont été être ce cet cette
ces se sa son ses qui que quoi quel quelle quels quelles comment pourquoi quand où dont il elle ils elles on nous vous je
tu me te ne pas plus mais donc car si y c qu n s j m t""".split())
STOP = EN_STOP | FR_STOP
_TOKEN = re.compile(r"\d+(?:[.,]\d+)+|[a-z0-9]+(?:[-_][a-z0-9]+)*")  # decimals stay one token


def strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def normalize(s: str) -> str:
    return strip_accents(s).lower()


def stem(t: str) -> str:
    """Very light plural stripping, enough to match 'bolts'/'bolt' and 'moteurs'/'moteur'."""
    if len(t) > 4 and t.endswith("s") and not t.endswith("ss"):
        return t[:-1]
    return t


def tokenize(text: str, drop_stop: bool = True) -> list[str]:
    out: list[str] = []
    for tok in _TOKEN.findall(normalize(text)):
        parts = [tok]
        if "-" in tok or "_" in tok:
            parts += re.split(r"[-_]", tok)
        for p in parts:
            if len(p) < 2 and not p.isdigit():
                continue
            if drop_stop and p in STOP:
                continue
            out.append(stem(p))
    return out


def sentences(text: str) -> list[str]:
    """Split into sentences/list items. Soft-wrapped lines (PDF/TXT hard wraps) are re-joined."""
    parts: list[str] = []
    text = re.sub(r"(?m)(^|(?<=\s))(\d{1,2})\.[ \t]+", "\\1\\2.\x00", text)  # protect list numbers ("3. Title")
    for para in re.split(r"\n{2,}", text):
        lines = [l.strip() for l in para.split("\n") if l.strip()]
        buf = ""
        for i, line in enumerate(lines):
            buf = f"{buf} {line}".strip()
            nxt = lines[i + 1] if i + 1 < len(lines) else ""
            wrapped = nxt and not re.search(r"[.!?:;]$", line) and (nxt[0].islower() or len(line) >= 55) \
                and not re.match(r"^(\d+[.)]\s|[-•*]\s)", nxt) and "|" not in line
            if not wrapped:
                parts += [x.strip().replace("\x00", " ") for x in re.split(r"(?<=[.!?;])\s+(?=[A-Z0-9À-Ý\[\"(•\-])", buf) if x.strip()]
                buf = ""
    return parts


def concepts(text: str) -> list[tuple[str, tuple[str, ...]]]:
    """Query/claim terms as (whole_token, parts). 'ra-200' is ONE concept (matched by the whole token or all its parts)."""
    out = []
    for tok in _TOKEN.findall(normalize(text)):
        if "-" in tok or "_" in tok:
            parts = tuple(stem(p) for p in re.split(r"[-_]", tok) if p and p not in STOP and (len(p) >= 2 or p.isdigit()))
            out.append((stem(tok), parts))
        elif tok not in STOP and (len(tok) >= 2 or tok.isdigit()):
            out.append((stem(tok), ()))
    return list(dict.fromkeys(out))


def concept_hit(c: tuple[str, tuple[str, ...]], tokset: set[str]) -> bool:
    return c[0] in tokset or (bool(c[1]) and all(p in tokset for p in c[1]))


def identifiers(text: str) -> list[str]:
    """Alphanumeric identifiers such as 'm10' or 'e402' (letters AND digits) - the terms that must never be guessed."""
    return [t for t in dict.fromkeys(_TOKEN.findall(normalize(text))) if re.search(r"[a-z]", t) and re.search(r"\d", t) and "-" not in t]


def numbers(text: str) -> list[str]:
    text = re.sub(r"\[\d+(?:\s*,\s*\d+)*\]", " ", text)  # drop citation markers
    return [n.replace(",", ".") for n in re.findall(r"\d+(?:[.,]\d+)?", text)]


_FR_ONLY = FR_STOP - EN_STOP - {"a", "y", "c", "d", "l", "n", "s", "j", "m", "t"}
_EN_ONLY = EN_STOP - FR_STOP


def detect_language(text: str) -> str:
    words = re.findall(r"[a-zà-ÿ']+", text.lower())
    fr = sum(w in _FR_ONLY for w in words) + sum(bool(re.search(r"[éèêàùçôîû]", w)) for w in words)
    en = sum(w in _EN_ONLY for w in words)
    return "fr" if fr > en else "en"
