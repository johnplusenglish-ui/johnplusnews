#!/usr/bin/env python3
"""Build the johnplusnews site into docs/ (the folder GitHub Pages publishes).

    python3 build.py            build
    python3 build.py --serve    build, then preview at http://localhost:8123

Each article is one plain text file in content/ (see README.md).
"""
import datetime as dt
import hashlib
import json
import legal
import html
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CONTENT = ROOT / "content"
STATIC = ROOT / "static"
OUT = ROOT / "docs"

SITE = {
    "owner": "",                                          # a trading name, if you want one shown on the legal pages
    "legal_name": "",                                     # your full legal name, for example "John Murphy". Shown in the privacy notice, terms and contact page
    "address": "",                                        # a business address people can write to
    "email": "",                                          # for example "hello@example.com"
    "vat": "",                                            # VAT number, only if you are registered
    "cro": "",                                            # business name registration number (Companies Registration Office), only if registered
    "name": "johnplusnews",
    "url": "https://johnplusnews.com",
    "tagline": "News articles from around the world for English learners.",
    "social": [
        ("Telegram", "https://t.me/johnplusenglishchannel"),
        ("Instagram", "https://www.instagram.com/johnplusenglish/"),
    ],
}

NAV = [("/", "Articles"), ("/teens/", "Teens"), ("/about/", "About"), ("/saved/", "Saved")]
# My words, the word list under each article and the dictionary look-ups are switched off (John, 2026-12-02:
# the site is free with a donation option, and look-ups of new words cost money). Highlighting stays, and
# signed-in readers' highlights and progress still reach the Teacher view. True brings it all back.
WORDS_ON = False
KOFI = "https://ko-fi.com/johnplusenglish"
# a coffee cup, drawn here so the Ko-fi buttons need no image or third-party script
CUP_ICON = ('<svg class="cup" viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" focusable="false">'
            '<path d="M4 9h12v5a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5V9z" fill="currentColor"/>'
            '<path d="M16 10.5h1.5a2.5 2.5 0 0 1 0 5H16" fill="none" stroke="currentColor" stroke-width="2"/>'
            '<path d="M8 3.5c0 1.2 1 1.3 1 2.5M11.5 3.5c0 1.2 1 1.3 1 2.5" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>')   # where a reader can support the site; linked in the footer, after a lesson and on the worksheet
TEENS_ON = False  # set by build(): the Teens link and page exist only once a Teens lesson is published
LEVELS = ["Core", "Intermediate", "Advanced"]
AUDIO_ON = False   # recordings and the Listen player are paused; the audio files and "audio:" lines stay in the articles
LANGUAGE_ON = False  # the useful-language boxes are paused; the lists stay in the article files
FREE_COUNT = 3  # unused; site.json "free_articles" decides what readers who are not signed in can open
FREE_SLUGS = set()
ALL_FREE = False   # every article open to everyone: no Free badges, no members notes, no free list page
DEFAULT_LEVEL = "Intermediate"  # the tab a new reader lands on (the first one if an article has no Intermediate)


def esc(s):
    return html.escape(s, quote=True)


def fail(path, msg):
    sys.exit("Error in {}: {}".format(path.name, msg))


# ----------------------------------------------------------------- settings
SETTINGS_FILE = ROOT / "site.json"


def read_settings():
    try:
        data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    free = data.get("free_articles", "all")        # what readers who are not signed in can read: a list of article slugs, a number (that many of the newest), or "all" (the default, so a missing line never locks anything)
    if isinstance(free, list):
        free = [x for x in free if isinstance(x, str) and x] or "all"
    elif free != "all":
        free = free if isinstance(free, int) and free >= 0 else "all"
    return {"free_articles": free}


def shown_date(a, short=False):
    """The date readers see. An article can carry a label such as "August 2026" when only the month is known;
    the real date underneath still decides the order."""
    return a.get("date_label") or fmt(a["date"], short)


def fmt(d, short=False):
    return "{} {}".format(d.day, d.strftime("%b %Y" if short else "%B %Y"))


# ---------------------------------------------------------------- text to html

def inline(s):
    s = html.escape(s, quote=False)

    def link(m):
        url = m.group(2).replace('"', "&quot;")
        return '<a href="{}">{}</a>'.format(url, m.group(1))

    s = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+|/[^)\s]*)\)", link, s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    return s


def asset(src):
    """Local image paths are relative to static/ and served from the site root."""
    return src if src.startswith("http") else "/" + src.lstrip("/")


def small(src):
    """The 700px (hero) or 500px (card) copy of a local image, if one has been made."""
    if not src or src.startswith("http"):
        return ""
    rel = src.lstrip("/")
    parts = rel.rsplit("/", 1)
    if len(parts) != 2:
        return ""
    cand = parts[0] + "/small/" + parts[1]
    return "/" + cand if (STATIC / cand).exists() else ""


def srcset(src, wide_w):
    """A phone does not need the full-width file. Offer the small copy too and let the browser choose."""
    s = small(src)
    if not s:
        return ""
    return ' srcset="{} {}w, {} {}w"'.format(esc(s), 700 if wide_w > 1000 else 500, esc(asset(src)), wide_w)


def body_html(text):
    out = []
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = [l.rstrip() for l in block.strip().splitlines()]
        if not lines:
            continue
        first = lines[0]
        img = re.fullmatch(r"!\[([^\]]*)\]\(([^)\s]+)\)", first) if len(lines) == 1 else None
        if img:
            out.append('<figure><img src="{}" alt="{}" loading="lazy"></figure>'.format(
                esc(asset(img.group(2))), esc(img.group(1))))
        elif first.startswith("## "):
            out.append("<h2>{}</h2>".format(inline(first[3:])))
        elif first.startswith("### "):
            out.append("<h3>{}</h3>".format(inline(first[4:])))
        elif all(l.startswith("- ") for l in lines):
            out.append("<ul>{}</ul>".format("".join("<li>{}</li>".format(inline(l[2:])) for l in lines)))
        elif all(l.startswith(">") for l in lines):
            inner = " ".join(l.lstrip(">").strip() for l in lines)
            out.append("<blockquote><p>{}</p></blockquote>".format(inline(inner)))
        else:
            out.append("<p>{}</p>".format(inline(" ".join(lines))))
    return "\n".join(out)


IRREGULAR = {"be": ["is", "are", "was", "were", "been", "being"], "break": ["broke", "broken"], "bring": ["brought"],
             "buy": ["bought"], "catch": ["caught"], "come": ["came"], "cut": ["cut"], "do": ["did", "done"],
             "draw": ["drew", "drawn"], "fall": ["fell", "fallen"], "feel": ["felt"], "find": ["found"], "fly": ["flew", "flown"],
             "get": ["got"], "give": ["gave", "given"], "go": ["went", "gone"], "grow": ["grew", "grown"], "have": ["has", "had"],
             "hold": ["held"], "keep": ["kept"], "lead": ["led"], "leave": ["left"], "lose": ["lost"], "make": ["made"],
             "pay": ["paid"], "put": ["put"], "run": ["ran"], "say": ["said"], "see": ["saw", "seen"], "sell": ["sold"],
             "shut": ["shut"], "sit": ["sat"], "speak": ["spoke", "spoken"], "stand": ["stood"], "take": ["took", "taken"],
             "tell": ["told"], "think": ["thought"], "throw": ["threw", "thrown"], "win": ["won"], "write": ["wrote", "written"],
             "lay": ["laid"], "dig": ["dug"], "wear": ["wore", "worn"], "deal": ["dealt"], "teach": ["taught"], "wake": ["woke", "woken"], "begin": ["began", "begun"],
             "choose": ["chose", "chosen"], "hide": ["hid", "hidden"], "mean": ["meant"], "meet": ["met"], "spend": ["spent"],
             "strike": ["struck"], "stick": ["stuck"], "fight": ["fought"], "seek": ["sought"], "build": ["built"], "send": ["sent"],
             "sleep": ["slept"], "understand": ["understood"], "set": ["set"], "let": ["let"], "spread": ["spread"], "shut": ["shut"],
             "swim": ["swam", "swum"], "ride": ["rode", "ridden"], "rise": ["rose", "risen"], "forget": ["forgot", "forgotten"]}
PLACEHOLDERS = {"someone", "somebody", "something", "sb", "sth", "one's", "someone's", "your", "yourself", "oneself",
                "you", "them", "him", "her", "his", "their", "its", "my", "our", "themselves", "himself", "herself"}


def word_forms(w):
    """A verb and the forms it may take in the text: turn, turns, turned, turning; tip, tipped; carry, carried; go, went."""
    forms = {w, w + "s", w + "es", w + "ed", w + "d", w + "ing"}
    if w.endswith("e"):
        forms.add(w[:-1] + "ing")
    if w.endswith("y"):
        forms.update({w[:-1] + "ies", w[:-1] + "ied"})
    if len(w) >= 3 and w[-1] not in "aeiouwxy" and w[-2] in "aeiou" and w[-3] not in "aeiou":
        forms.update({w + w[-1] + "ed", w + w[-1] + "ing"})
    forms.update(IRREGULAR.get(w, []))
    return sorted(forms, key=len, reverse=True)


def term_pattern(term):
    """Finds a listed item in the text: the first word may be inflected (turn up, turned up), a leading 'a', 'an' or
    'the' is optional, and 'someone', 'something', 'your' and the like may stand for up to three words of the text."""
    words = html.escape(term, quote=False).split()
    out, need_sep, verb_done = "", False, False
    for i, w in enumerate(words):
        lw = w.lower()
        if w in ("X", "Y"):
            out += (r"\s+" if need_sep else "") + r"[A-Za-z'\u2019-]+(?:\s+[A-Za-z'\u2019-]+){0,5}"
            need_sep = True
            continue
        if lw in PLACEHOLDERS:
            out += r"(?:\s+[A-Za-z'’-]+(?:\s+[A-Za-z'’-]+){0,2})?" if need_sep else r"(?:[A-Za-z'’-]+(?:\s+[A-Za-z'’-]+){0,2}\s+)?"
            continue
        if i == 0 and lw in ("a", "an", "the"):
            out += r"(?:(?:a|an|the)\s+)?"
            continue
        if not verb_done:
            piece = "(?:" + "|".join(re.escape(f) for f in word_forms(lw)) + ")"
            verb_done = True
        else:
            piece = re.escape(w)
        out += (r"\s+" if need_sep else "") + piece
        need_sep = True
    return re.compile(r"(?<![A-Za-z])" + out + r"(?![A-Za-z])", re.I)


def mark_language(html_text, items, path=None, level=""):
    """Underline the first place each useful-language item appears in a level's text (a dotted line that shows the
    meaning on tap). An item whose exact words are not in the text is still listed; a note is printed so the wording
    can be fixed."""
    if not items:
        return html_text
    parts = re.split(r"(<[^>]+>)", html_text)
    for it in items:
        pat = term_pattern(it["term"])
        found = False
        for i, seg in enumerate(parts):
            if not seg or seg.startswith("<"):
                continue
            m = pat.search(seg)
            if m:
                parts[i] = (seg[:m.start()] + '<span class="kl" tabindex="0" data-term="{}" data-kind="{}" data-meaning="{}">{}</span>'.format(
                    esc(it["term"]), esc(it["kind"]), esc(it["meaning"]), m.group(0)) + seg[m.end():])
                parts = re.split(r"(<[^>]+>)", "".join(parts))  # keep tags separate from text for the next item
                found = True
                break
        if not found:
            print("  note: '{}' is listed as {} language but its exact words are not in that text ({})".format(
                it["term"], level, path.name if path else "?"))
    return "".join(parts)


def plain(text):
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    t = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", t)
    return re.sub(r"[#>*\-]+\s*", "", t)


# -------------------------------------------------------------------- content

def split_article(raw):
    """Split an article file into (header dict, body text). Raises ValueError if malformed."""
    parts = re.split(r"^---[ \t]*$", raw, maxsplit=1, flags=re.M)
    if len(parts) != 2:
        raise ValueError("put a line containing only --- between the header and the text")
    meta = {}
    for line in parts[0].strip().splitlines():
        if ":" not in line:
            raise ValueError("header line without a colon: " + line)
        k, v = line.split(":", 1)
        meta[k.strip().lower()] = v.strip()
    return meta, parts[1].strip()


VERSION_MARK = re.compile(r"^===[ \t]*([A-Za-z][A-Za-z0-9-]*)[ \t]*===[ \t]*$", re.M)


HEAD_LINE = re.compile(r"^(title|summary|audio|voice):[ \t]*(.*)$", re.I)

# Optional question sets, written as === Before you read === and === Talk about it === followed by one question per line.
ANY_MARK = re.compile(r"^===[ \t]*([A-Za-z][A-Za-z0-9 -]*?)[ \t]*===[ \t]*$", re.M)
QUESTION_SETS = [("before", "Before you read"), ("after", "Talk about it")]
SET_KEYS = {label.lower(): key for key, label in QUESTION_SETS}
# Optional "useful language" lists, one per level, written as === Core language === followed by one item per line:
#   - turn up (phrasal verb): to arrive somewhere
LANG_MARK = re.compile(r"^(" + "|".join(re.escape(l) for l in LEVELS) + r") language$", re.I)
# Questions may instead be written per level, as === Core before you read === and === Core talk about it ===,
# following the same shape as the language lists. An article may use the shared sets or the per-level sets.
QSET_MARK = re.compile(r"^(" + "|".join(re.escape(l) for l in LEVELS) + r") (" +
                       "|".join(re.escape(lbl) for _, lbl in QUESTION_SETS) + r")$", re.I)
LANG_LINE = re.compile(r"^(.+?)\s*\(([A-Za-z][A-Za-z /-]*)\)\s*:\s*(.+)$")
LANG_GROUPS = [("adjective", "Adjectives"), ("phrasal", "Phrasal verbs"), ("phrase", "Phrases"), ("other", "Other words")]


def lang_group(kind):
    k = kind.lower()
    if "adj" in k:
        return "adjective"
    if "phrasal" in k:
        return "phrasal"
    if any(w in k for w in ("idiom", "phrase", "expression", "collocation", "saying")):
        return "phrase"
    return "other"


def clean_language(text):
    """One item per line, 'term (type): meaning'. Returns [{'term', 'kind', 'meaning', 'group'}]. Raises ValueError."""
    out = []
    for line in text.splitlines():
        line = BULLET.sub("", line.strip()).strip()
        if not line:
            continue
        m = LANG_LINE.match(line)
        if not m:
            raise ValueError("a language line must look like 'turn up (phrasal verb): to arrive somewhere', not '{}'".format(line[:60]))
        term, kind, meaning = m.group(1).strip(), " ".join(m.group(2).split()).lower(), m.group(3).strip()
        out.append({"term": term, "kind": kind, "meaning": meaning, "group": lang_group(kind)})
    return out
BULLET = re.compile(r"^(?:[-*\u2022]|\d+[.)])\s+")


def clean_questions(text):
    """One question per line. A leading dash, bullet or number is dropped."""
    out = []
    for line in text.splitlines():
        line = BULLET.sub("", line.strip()).strip()
        if line:
            out.append(line)
    return out


def split_sections(body):
    """Take the question sets and the useful-language lists out of an article body.
    Returns (the rest of the body, {'before': [...], 'after': [...], 'language': {level: [items]}})."""
    marks = list(ANY_MARK.finditer(body))
    sets = {"before": [], "after": [], "language": {}, "levels": {}, "activity": ""}
    if not marks:
        return body, sets
    kept = [body[:marks[0].start()]]
    levels = {l.lower(): l for l in LEVELS}
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(body)
        name = m.group(1).strip()
        key = SET_KEYS.get(name.lower())
        lang = LANG_MARK.match(name)
        qset = QSET_MARK.match(name)
        if qset:
            level, which = levels[qset.group(1).lower()], SET_KEYS[qset.group(2).lower()]
            per = sets["levels"].setdefault(level, {})
            if which in per:
                raise ValueError("'{}' appears twice".format(name))
            per[which] = clean_questions(body[m.end():end])
        elif name.lower() == "activity":
            if sets["activity"]:
                raise ValueError("'Activity' appears twice")
            sets["activity"] = body[m.end():end].strip()
        elif key:
            if sets[key]:
                raise ValueError("'{}' appears twice".format(name))
            sets[key] = clean_questions(body[m.end():end])
        elif lang:
            level = levels[lang.group(1).lower()]
            if level in sets["language"]:
                raise ValueError("'{} language' appears twice".format(level))
            sets["language"][level] = clean_language(body[m.end():end])
        else:
            kept.append(body[m.start():end])
    return "".join(kept), sets


def take_head(text):
    """A version may start with its own 'title:', 'summary:', 'audio:' (a recording of it) and 'voice:' (who is
    speaking, shown beside the player) lines, then a blank line. Returns ({'title','summary','audio','voice'}, rest-of-text)."""
    empty = {"title": "", "summary": "", "audio": "", "voice": ""}
    own = dict(empty)
    lines = text.split("\n")
    i = 0
    while i < len(lines) and HEAD_LINE.match(lines[i]):
        m = HEAD_LINE.match(lines[i])
        own[m.group(1).lower()] = m.group(2).strip()
        i += 1
    if i == 0 or (i < len(lines) and lines[i].strip()):
        return dict(empty), text
    return own, "\n".join(lines[i:]).strip()


def parse_versions(meta, body):
    """Return [{'level','text','title','summary'}] in LEVELS order. An article is either one text with a
    'level:' header, or several texts, each starting with a line like === Advanced ===. A version may
    also carry its own headline and subheading (title:/summary: lines right after its marker).
    Question sets (=== Before you read === and so on) are ignored here; see split_sections. Raises ValueError."""
    body = split_sections(body)[0]
    levels = {l.lower(): l for l in LEVELS}
    marks = list(VERSION_MARK.finditer(body))
    if not marks:
        level = levels.get(meta.get("level", "").lower())
        if not level:
            raise ValueError("add a 'level:' header, or start each version with a line like === Advanced ===")
        if not body.strip():
            raise ValueError("the article text is empty")
        return [{"level": level, "text": body.strip(), "title": "", "summary": "",
                 "audio": meta.get("audio", "") if AUDIO_ON else "", "voice": meta.get("voice", "")}]
    if body[:marks[0].start()].strip():
        raise ValueError("there is text before the first === level === line")
    out = []
    for i, m in enumerate(marks):
        level = levels.get(m.group(1).lower())
        if not level:
            raise ValueError("unknown level '{}' (use {})".format(m.group(1), ", ".join(LEVELS)))
        end = marks[i + 1].start() if i + 1 < len(marks) else len(body)
        own, text = take_head(body[m.end():end].strip())
        if not text:
            raise ValueError("the {} version is empty".format(level))
        out.append({"level": level, "text": text, "title": own["title"], "summary": own["summary"],
                    "audio": own["audio"] if AUDIO_ON else "", "voice": own["voice"]})
    names = [v["level"] for v in out]
    if len(set(names)) != len(names):
        raise ValueError("the same level appears twice")
    return sorted(out, key=lambda v: LEVELS.index(v["level"]))


def split_versions(meta, body):
    """Return [(level, text)] in LEVELS order (the simple form of parse_versions)."""
    return [(v["level"], v["text"]) for v in parse_versions(meta, body)]


def tag_slug(label):
    """'Health & Fitness' -> 'health-fitness' (used in the address of a topic page)."""
    t = unicodedata.normalize("NFKD", label).encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def parse_tags(value):
    """'Technology, Society' -> [{'label': 'Technology', 'slug': 'technology'}, ...]. Duplicates (same address) are dropped."""
    out, seen = [], set()
    for raw in (value or "").split(","):
        label = re.sub(r"\s+", " ", raw).strip()
        slug = tag_slug(label)
        if label and slug and slug not in seen:
            seen.add(slug)
            out.append({"label": label, "slug": slug})
    return out


def load_exercises(slug):
    """One file per article, content/exercises/<slug>.json, written by hand or by the
    exercise script. An article without one simply shows no exercise row."""
    f = CONTENT / "exercises" / (slug + ".json")
    if not f.exists():
        return None
    try:
        return json.loads(f.read_text(encoding="utf-8"))["levels"]
    except Exception as err:
        raise SystemExit("{}: {}".format(f.name, err))


def parse_source(value):
    """'The Guardian | https://...' -> ('The Guardian', 'https://...'). A bare address uses its host as the name."""
    bits = [b.strip() for b in value.split("|", 1)]
    if len(bits) == 2:
        return bits[0], bits[1]
    if bits[0].startswith("http"):
        return re.sub(r"^https?://(www\.)?", "", bits[0]).split("/")[0], bits[0]
    return bits[0], ""


def parse_article(path):
    try:
        meta, body = split_article(path.read_text(encoding="utf-8"))
    except ValueError as e:
        fail(path, str(e))
    for key in ("title", "date"):
        if not meta.get(key):
            fail(path, "missing '{}' in the header".format(key))
    try:
        date = dt.date.fromisoformat(meta["date"])
    except ValueError:
        fail(path, "date must look like 2026-10-13")
    try:
        versions = parse_versions(meta, body)
        questions = split_sections(body)[1]
        language = questions["language"] if LANGUAGE_ON else {}
    except ValueError as e:
        fail(path, str(e))
    if meta.get("draft", "").lower() in ("yes", "true", "1"):
        print("  skipped draft: " + path.name)
        return None

    summary = meta.get("summary", "")
    if not summary:
        first_para = plain(re.split(r"\n\s*\n", versions[0]["text"])[0]).replace("\n", " ").strip()
        summary = first_para if len(first_para) <= 170 else first_para[:167].rsplit(" ", 1)[0] + "..."

    sources = []
    for key, dkey in (("source", "source-date"), ("source-2", "source-2-date"), ("source-3", "source-3-date")):
        if meta.get(key):
            n, u = parse_source(meta[key])
            sources.append({"name": n, "url": u, "date": meta.get(dkey, "")})
    source_name = sources[0]["name"] if sources else ""
    source_url = sources[0]["url"] if sources else ""
    audience = meta.get("audience", "").strip().lower()
    try:
        order = int(meta.get("order", "0") or 0)
    except ValueError:
        fail(path, "order must be a number")

    slug = re.sub(r"^\d{4}-\d{2}-\d{2}-", "", path.stem)
    return {
        "slug": slug,
        "title": meta["title"],
        "date": date,
        "date_label": meta.get("date-label", ""),
        "summary": summary,
        "levels": [v["level"] for v in versions],
        "image": meta.get("image", ""),
        "image_alt": meta.get("image-alt", ""),
        "image_credit": meta.get("image-credit", "") if meta.get("image") else "",
        "image_credit_url": meta.get("image-credit-url", "") if meta.get("image") else "",
        "image_licence": meta.get("image-licence", "") if meta.get("image") else "",
        "image_licence_url": meta.get("image-licence-url", "") if meta.get("image") else "",
        "image_credit_note": meta.get("image-credit-note", "") if meta.get("image") else "",
        "image_credit_label": meta.get("image-credit-label", "") if meta.get("image") else "",
        "source_name": source_name,
        "source_url": source_url,
        "sources": sources,
        "audience": audience,
        "teens": audience == "teens",
        "featured": meta.get("featured", "").strip().lower() in ("1", "yes", "true"),
        "category": meta.get("category", ""),
        "short_title": meta.get("short-title", "").strip(),
        "related": [x.strip() for x in meta.get("related", "").split(",") if x.strip()],   # companion stories, by slug
        "order": order,
        "questions": questions,
        "exercises": load_exercises(slug),
        "layout": meta.get("layout", "").strip().lower(),
        "lesson": load_lesson(slug),
        "tags": parse_tags(meta.get("tags", "")),
        "versions": [
            {"level": v["level"], "html": mark_language(body_html(v["text"]), language.get(v["level"], []), path, v["level"]),
             "language": language.get(v["level"], []),
             "title": v["title"] or meta["title"], "summary": v["summary"] or summary,
             "audio": asset(v["audio"]) if v["audio"] else "", "voice": v["voice"]}
            for v in versions
        ],
    }


def added_at(path):
    """When the article file was first saved in git, so that articles with the same date show the newest first.
    A file git does not know about (a preview, or a new draft) uses its modified time."""
    try:
        out = subprocess.run(["git", "log", "--diff-filter=A", "--format=%ct", "--", path.name], cwd=str(path.parent),
                             capture_output=True, text=True, timeout=20).stdout.split()
        if out:
            return max(int(x) for x in out)
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return int(path.stat().st_mtime)


def load_articles(content_dir=CONTENT):
    arts, seen = [], {}
    for path in sorted(content_dir.glob("*.md")):
        a = parse_article(path)
        if not a:
            continue
        a["added"] = added_at(path)
        if a["slug"] in seen:
            fail(path, "same slug as " + seen[a["slug"]])
        seen[a["slug"]] = path.name
        arts.append(a)
    arts.sort(key=lambda a: (a["date"], a["added"], a["slug"]), reverse=True)
    return arts


def url_of(a):
    return "/articles/{}/".format(a["slug"])


# ------------------------------------------------------------------- templates

# editorial.css is the December 2026 redesign. It follows style.css in the same file, and it is screen only,
# so the printed pages keep the look they had.
CSS = (ROOT / "style.css").read_text(encoding="utf-8") + "\n" + (ROOT / "editorial.css").read_text(encoding="utf-8")
CSS_NAME = "styles.{}.css".format(hashlib.md5(CSS.encode("utf-8")).hexdigest()[:8])   # the digest in the name lets it cache forever


def jsonld(obj):
    return '<script type="application/ld+json">{}</script>\n'.format(
        json.dumps(obj, ensure_ascii=False, separators=(",", ":")))


def page(path, main, title=None, desc=None, current=None, image=None, kind="website", wide=False, head_extra="",
         article=None):
    full_title = SITE["name"] + " | " + SITE["tagline"].rstrip(".") if title is None else "{} | {}".format(title, SITE["name"])
    desc = desc or SITE["tagline"]
    canon = SITE["url"] + path
    nav = "".join(
        '<a class="nav-{}" href="{}"{}>{}</a>'.format(
            label.lower().replace(" ", "-"), href, ' aria-current="page"' if href == current else "", label)
        for href, label in NAV if href != "/teens/" or TEENS_ON
    )
    head_extra = ((GUEST_JS if accounts_on() else "") + head_extra + account_scripts()
                  + (versioned("track.js") + versioned("feedback.js") if article is not None and accounts_on() else "")
                  + goatcounter_script() + versioned("save.js") + motion_scripts(article is not None))
    img_url = (image if image.startswith("http") else SITE["url"] + asset(image)) if image else ""
    og_image = ('<meta property="og:image" content="{u}">\n'
                '<meta property="og:image:width" content="1400">\n'
                '<meta property="og:image:height" content="933">\n'
                '<meta property="og:image:alt" content="{alt}">').format(
                    u=esc(img_url), alt=esc((article or {}).get("image_alt") or SITE["name"])) if img_url else ""
    card = "summary_large_image" if img_url else "summary"
    twitter = ('<meta name="twitter:card" content="{c}">\n'
               '<meta name="twitter:title" content="{t}">\n'
               '<meta name="twitter:description" content="{d}">\n').format(c=card, t=esc(full_title), d=esc(desc))
    if img_url:
        twitter += '<meta name="twitter:image" content="{}">\n'.format(esc(img_url))
    ld = ""
    if article:
        node = {"@context": "https://schema.org", "@type": "NewsArticle",
                "headline": article["versions"][default_index(article["versions"])]["title"],
                "description": desc, "url": canon, "mainEntityOfPage": canon,
                "datePublished": str(article["date"]), "dateModified": str(article["date"]),
                "inLanguage": "en",
                "author": {"@type": "Person", "name": "John"},
                "publisher": {"@type": "Organization", "name": SITE["name"], "url": SITE["url"]}}
        if img_url:
            node["image"] = [img_url]
        if article["tags"]:
            node["articleSection"] = article["tags"][0]["label"]
            node["keywords"] = ", ".join(t["label"] for t in article["tags"])
        ld = jsonld(node)
    elif path == "/":
        ld = jsonld({"@context": "https://schema.org", "@type": "WebSite", "name": SITE["name"],
                     "url": SITE["url"], "description": SITE["tagline"],
                     "publisher": {"@type": "Organization", "name": SITE["name"], "url": SITE["url"]}})
    og_image += "\n" + twitter + ld
    return """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{canon}">
<meta property="og:site_name" content="{name}">
<meta property="og:type" content="{kind}">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{canon}">
{og_image}
<link rel="icon" href="/favicon.svg?v=2" type="image/svg+xml">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="manifest" href="/manifest.webmanifest">
<link rel="preload" href="/fonts/outfit-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/fonts/newsreader-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/fonts/newsreader-display.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/{css}">
{head_extra}
</head>
<body{body_class}>
<a class="skip" href="#main">Skip to content</a>
<header class="site-header">
  <div class="wrap">
    <a class="brand" href="/"><span class="wm">john<span>plus</span>news</span></a>
    <nav class="site-nav" aria-label="Main">{nav}</nav>{kofibtn}{acct}
  </div>
</header>
<main id="main">
{main}
</main>
{prefetch}<footer class="site-footer">
  <div class="wrap"><span>{name}. {tagline}</span><nav class="foot-links" aria-label="About this site"><a href="/about/">About</a><a href="/privacy/">Privacy</a><a href="/terms/">Terms</a><a href="/contact/">Contact</a><a class="foot-kofi" href="{kofi}" target="_blank" rel="noopener">{cup}Support this site</a></nav></div>
</footer>
</body>
</html>
""".format(title=esc(full_title), desc=esc(desc), canon=esc(canon), name=SITE["name"], kind=kind, kofi=KOFI, cup=CUP_ICON,
           # not in the header of Teens pages: those readers are under 18
           kofibtn="" if current == "/teens/" else '<a class="kofi-btn tourkofi" href="{}" target="_blank" rel="noopener" aria-label="Support johnplusnews on Ko-fi">{}<span>Support</span></a>'.format(KOFI, CUP_ICON),
           og_image=og_image, css=CSS_NAME, nav=nav, main=main, tagline=SITE["tagline"],
           acct=ACCT_SLOT if accounts_on() else "", prefetch=PREFETCH_JS,
           body_class=' class="wide{}"'.format(" home" if path == "/" else "") if wide else "", head_extra=head_extra)


# The header's account corner is written into the page so the space is already there
# before account.js runs. Without it the nav slid sideways on every single page load.
ACCT_SLOT = ('<div class="acct" id="acct">'
             '<button class="acct-btn" type="button" data-acct-signin>Sign in</button>'
             '</div>')


# Clicks feel instant because the page is already being fetched by the time the
# button goes down. Chrome reads the speculation rules (hover, then prefetch);
# every other browser gets the same thing from the few lines of script below it.
PREFETCH_JS = """<script type="speculationrules">
{"prefetch":[{"where":{"href_matches":"/*"},"eagerness":"moderate"}]}
</script>
<script>
(function(){
  if (HTMLScriptElement.supports && HTMLScriptElement.supports("speculationrules")) return;
  if (!document.createElement("link").relList.supports("prefetch")) return;
  var done = {}, slow = navigator.connection && (navigator.connection.saveData || /2g/.test(navigator.connection.effectiveType || ""));
  if (slow) return;
  function warm(e){
    var a = e.target.closest && e.target.closest("a[href]");
    if (!a || a.origin !== location.origin || a.hasAttribute("download") || a.target) return;
    var u = a.href.split("#")[0];
    if (u === location.href.split("#")[0] || done[u]) return;
    done[u] = 1;
    var l = document.createElement("link"); l.rel = "prefetch"; l.href = u; document.head.appendChild(l);
  }
  document.addEventListener("mouseover", warm, {passive:true});
  document.addEventListener("touchstart", warm, {passive:true});
})();
</script>
"""


def levels_label(a):
    return ", ".join(a["levels"])


def default_index(versions):
    """Index of the version shown first: Intermediate if the article has it, otherwise the first version."""
    for i, v in enumerate(versions):
        if v["level"] == DEFAULT_LEVEL:
            return i
    return 0


def card_meta(a):
    """On a card: the main topic (if any) and the date. The levels are inside the article, so they are not repeated here."""
    topics = a["tags"][0]["label"] if a["tags"] else ""
    first = '<span class="lvl">{}</span>'.format(esc(topics)) if topics else ""
    return '<p class="meta">{}<span class="c-date">{}</span></p>'.format(first, shown_date(a, short=True))


def article_meta(a):
    """One line above the headline: what the story is about, and when it ran."""
    v = a["versions"]
    label = a["category"] if a["teens"] else (a["tags"][0]["label"] if a["tags"] else "")
    bits = []
    if label:
        bits.append('<span class="story-id">{}</span>'.format(esc(label)))
    if len(v) == 1:
        bits.append('<span class="lvl">{}</span>'.format(esc(v[0]["level"])))
    bits.append('<span class="art-date">{}</span>'.format(esc(shown_date(a))))
    return '<p class="art-meta">{}</p>'.format("".join(bits))


TAB_SHORT = {"core": "Core", "intermediate": "Intermediate", "advanced": "Advanced"}
LEVEL_HELP = {
    "core": "Short sentences and everyday words.",
    "intermediate": "Longer sentences and more detail.",
    "advanced": "Natural language, richer detail and room for discussion.",
}


READ_WPM = 120   # an unhurried learner's reading speed, in words a minute


def read_times(a):
    """How long the text takes at each level. Not on the cards: nearly every story there would say the same."""
    d = default_index(a["versions"])
    return "".join('<span class="rt" data-qlevel="{}"{}>{} min read</span>'.format(
        v["level"].lower(), "" if i == d else " hidden",
        max(1, round(len(re.sub(r"<[^>]+>", " ", v["html"]).split()) / READ_WPM))) for i, v in enumerate(a["versions"]))


def level_tabs(a):
    """A small level switch for the date line. Only articles with more than one version have one."""
    v = a["versions"]
    if len(v) < 2:
        return ""
    d = default_index(v)
    tabs = "".join(
        '<button type="button" role="tab" id="tab-{k}" aria-controls="v-{k}" aria-selected="{sel}" tabindex="{ti}" data-level="{k}" data-title="{t}" data-sub="{u}" title="{help}" aria-label="{full}">{label}</button>'
        .format(full=esc(x["level"]), k=x["level"].lower(), sel="true" if i == d else "false", ti=0 if i == d else -1, t=esc(x["title"]), u=esc(x["summary"]),
                label=esc(TAB_SHORT.get(x["level"].lower(), x["level"])), help=esc(LEVEL_HELP.get(x["level"].lower(), "")))
        for i, x in enumerate(v))
    return '<div class="vtabs" role="tablist" aria-label="Reading level" data-tabs>{}</div>'.format(tabs)


def collect_topics(arts):
    """[{'slug','label','arts'}] for every tag in use, biggest first. The most used spelling of a label wins."""
    by = {}
    for a in arts:
        for t in a["tags"]:
            e = by.setdefault(t["slug"], {"slug": t["slug"], "labels": {}, "arts": []})
            e["labels"][t["label"]] = e["labels"].get(t["label"], 0) + 1
            e["arts"].append(a)
    out = []
    for e in by.values():
        label = sorted(e["labels"].items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
        out.append({"slug": e["slug"], "label": label, "arts": e["arts"]})
    out.sort(key=lambda t: (-len(t["arts"]), t["label"].lower()))
    return out


TOP_TOPICS = 6   # the busiest topics stay on the row; the rest sit behind More topics


def chips_html(topics, current=None):
    """Links to the topic pages. Only the busiest few are shown, so the page opens with stories
    rather than a wall of topics, and the rest are one click away."""
    if not topics:
        return ""
    def chip(slug, label, href):
        return '<a class="chip" href="{}"{}>{}</a>'.format(href, ' aria-current="page"' if slug == current else "", esc(label))
    head = [chip(None, "All topics", "/") if current else '<a class="chip" href="/" aria-current="page">All topics</a>']
    head += [chip(t["slug"], t["label"], "/tags/{}/".format(t["slug"])) for t in topics[:TOP_TOPICS]]
    rest = topics[TOP_TOPICS:]
    out = '<nav class="chips" aria-label="Topics">{}{}</nav>'.format(
        "".join(head),
        ('<button type="button" class="chip chip-more" id="moretopics" aria-expanded="false" '
         'aria-controls="alltopics">More topics</button>') if rest else "")
    if rest:
        out += '<nav class="chips chips-rest" id="alltopics" aria-label="More topics" hidden>{}</nav>'.format(
            "".join(chip(t["slug"], t["label"], "/tags/{}/".format(t["slug"])) for t in rest))
    return out


BROWSE_JS = (
    '(function(){var b=document.getElementById("browse");if(!b)return;'
    'var i=document.getElementById("q"),cards=[].slice.call(document.querySelectorAll("[data-q]")),'
    'none=document.getElementById("nomatch"),count=document.getElementById("rescount"),'
    'clear=document.getElementById("clearall"),more=document.getElementById("moretopics"),'
    'rest=document.getElementById("alltopics"),cats=document.getElementById("cats"),'
    'pager=document.getElementById("pager"),pages=document.getElementById("pager-pages"),'
    'secs=[].slice.call(document.querySelectorAll("[data-browse-hide]")),'
    'grid=[].slice.call(document.querySelectorAll(".gallery [data-q]")),cat="all",page=1;'
    'if(i)i.closest(".finder").hidden=false;'
    'var btns=cats?[].slice.call(cats.querySelectorAll("[data-cat]")):[];'
    'if(cats)cats.hidden=false;'
    # how many of the archive to show at once, by how much room there is
    'var hashCat=false;'
    'function per(){return window.matchMedia("(min-width: 901px)").matches?18:'
    'window.matchMedia("(min-width: 600px)").matches?12:10}'
    'function write(push){var u=new URL(location.href);var q=i?i.value.trim():"";'
    'q?u.searchParams.set("q",q):u.searchParams.delete("q");'
    'cat!=="all"?u.searchParams.set("topic",cat):u.searchParams.delete("topic");'
    'page>1?u.searchParams.set("page",page):u.searchParams.delete("page");'
    # the hash is kept unless it was the topic: a link from an email carries the sign-in
    # details there, and wiping it on load left the reader with no way to set a password
    'var s=u.pathname+u.search+(hashCat?"":location.hash);'
    'try{push?history.pushState({},"",s):history.replaceState({},"",s)}catch(e){}}'
    'function go(push){var t=(i?i.value:"").toLowerCase().split(/\\s+/).filter(Boolean),hits=[];'
    'cards.forEach(function(x){var q=x.getAttribute("data-q")||"";'
    'var okq=t.every(function(w){return q.indexOf(w)>-1});'
    'var okc=cat==="all"||x.getAttribute("data-cat")===cat;'
    'var ok=okq&&okc;x.hidden=!ok;if(ok)hits.push(x)});'
    'var filtering=t.length>0||cat!=="all";'
    'secs.forEach(function(s){s.hidden=filtering});'
    'var gal=document.querySelector(".gallery");if(gal)gal.classList.toggle("found",filtering);'
    # only the archive is paged; a search shows everything it found
    'var inGrid=hits.filter(function(x){return grid.indexOf(x)>-1});'
    'var n=per(),last=Math.max(1,Math.ceil(inGrid.length/n));'
    'if(page>last)page=last;'
    'if(!filtering&&inGrid.length>n){inGrid.forEach(function(x,k){x.hidden=k<(page-1)*n||k>=page*n})}'
    'if(none)none.hidden=hits.length>0;'
    'if(count)count.textContent=hits.length+(hits.length===1?" story":" stories")+(filtering?" found":"");'
    'if(clear)clear.hidden=!filtering;'
    'btns.forEach(function(x){x.setAttribute("aria-pressed",x.getAttribute("data-cat")===cat)});'
    'if(pager){var show=!filtering&&last>1;pager.hidden=!show;'
    'if(show){pages.textContent="";for(var p=1;p<=last;p++){(function(p){var a=document.createElement("button");'
    'a.type="button";a.className="pager-num"+(p===page?" on":"");a.textContent=p;'
    'if(p===page)a.setAttribute("aria-current","page");'
    'a.setAttribute("aria-label","Page "+p+" of "+last);'
    'a.addEventListener("click",function(){page=p;go(true);jump()});pages.appendChild(a)})(p)}'
    'pager.querySelector("[data-page-prev]").disabled=page<=1;'
    'pager.querySelector("[data-page-next]").disabled=page>=last}}'
    'write(push)}'
    'function jump(){var h=document.getElementById("latest");if(h)h.scrollIntoView({block:"start"})}'
    # topic links carry the search with them, so "sleep" then "Health" shows Health stories about sleep,
    # the same as choosing Health first and typing "sleep" after
    'var tlinks=[].slice.call(document.querySelectorAll(".chips a.chip[href]"));'
    'tlinks.forEach(function(a){a.setAttribute("data-base",a.getAttribute("href"))});'
    'function carry(){var q=i?i.value.trim():"";tlinks.forEach(function(a){var h=a.getAttribute("data-base");'
    'a.setAttribute("href",q?h+"?q="+encodeURIComponent(q):h)})}'
    'if(i)i.addEventListener("input",function(){page=1;go(false);carry()});'
    'btns.forEach(function(x){x.addEventListener("click",function(){cat=x.getAttribute("data-cat");page=1;go(true)})});'
    'function reset(){if(i)i.value="";cat="all";page=1;go(true);if(i)i.focus()}'
    'if(clear)clear.addEventListener("click",reset);'
    'var ce=document.getElementById("clearempty");if(ce)ce.addEventListener("click",reset);'
    'if(more&&rest)more.addEventListener("click",function(){var open=rest.hidden;rest.hidden=!open;'
    'more.setAttribute("aria-expanded",open);more.textContent=open?"Fewer topics":"More topics"});'
    'if(pager){pager.querySelector("[data-page-prev]").addEventListener("click",function(){if(page>1){page--;go(true);jump()}});'
    'pager.querySelector("[data-page-next]").addEventListener("click",function(){page++;go(true);jump()})}'
    # the state lives in the address, so Back puts the reader where they were
    'function read(){var u=new URL(location.href);if(i)i.value=u.searchParams.get("q")||"";'
    'var h=decodeURIComponent(location.hash.slice(1));'
    'var c=u.searchParams.get("topic")||h;'
    'cat=btns.some(function(x){return x.getAttribute("data-cat")===c})?c:"all";'
    'hashCat=!!h&&cat===h;'
    'page=Math.max(1,parseInt(u.searchParams.get("page")||"1",10)||1)}'
    'window.addEventListener("popstate",function(){read();go(false)});'
    'window.addEventListener("resize",function(){go(false)});'
    'read();go(false);carry()})();'
)


def browse_html(topics=(), current=None, chips=None, total=0, heading="Latest stories", tag="h2"):
    """The main archive: a section heading with the count beside it, then one toolbar of
    search and topics, then the stories themselves."""
    finder = ('<div class="finder"><input type="search" id="q" placeholder="Search stories" aria-label="Search stories" '
              'autocomplete="off" spellcheck="false"></div>')
    status = ('<p class="browse-status"><span id="rescount" role="status" aria-live="polite">{n} {w}</span>'
              '<button type="button" class="linkbtn" id="clearall" hidden>Clear filters</button></p>'
              ).format(n=total, w="story" if total == 1 else "stories")
    return ('<{t} class="sec-h vh" id="latest">{h}</{t}><div class="browse" id="browse">{c}<div class="browse-find">{s}{f}</div></div>'
            ).format(t=tag, h=esc(heading), c=chips if chips is not None else chips_html(topics, current), s=status, f=finder)


def search_text(a):
    """Everything the search box looks through for one article, in lower case."""
    bits = [a["title"], a["summary"]] + [v["title"] + " " + v["summary"] for v in a["versions"]] + [t["label"] for t in a["tags"]] + a["levels"]
    return re.sub(r"\s+", " ", " ".join(bits)).lower()


def card(a, first=False, at=1):
    if a["image"]:
        wide = "(max-width: 1200px) 60vw, 740px" if at % 18 in (0, 4, 11) else "(max-width: 1100px) 46vw, 350px"
        thumb = '<img src="{}"{} sizes="(max-width: 700px) 92vw, {}" alt="{}" width="1000" height="666" {} decoding="async">'.format(
            esc(asset(a.get("thumb") or a["image"])), srcset(a.get("thumb") or a["image"], 1000), wide, esc(a["image_alt"]),
            'fetchpriority="high"' if first else 'loading="lazy"')
    else:
        thumb = '<span class="blank">{}</span>'.format(esc(" \u00b7 ".join(t["label"] for t in a["tags"]) or levels_label(a)))
    return (
        '<li class="card" data-q="{q}"{free}><div class="thumb">{thumb}</div>{meta}'
        '<h2><a href="{url}">{title}</a></h2><p class="sub">{summary}</p></li>'
    ).format(thumb=thumb, meta=card_meta(a), url=url_of(a), title=esc(a["title"]), summary=esc(a["summary"]), q=esc(search_text(a)),
        free=' data-free="1"' if a["slug"] in FREE_SLUGS else "")


EMPTY_STATE = ('<div class="empty" id="nomatch" hidden><p class="empty-h">No stories found</p>'
               '<p class="empty-p">Try another word, choose a different topic, or clear the filters.</p>'
               '<button type="button" class="ex-btn" id="clearempty">Clear filters</button></div>')


PAGER = ('<nav class="pager-nav" id="pager" aria-label="More stories" hidden>'
         '<button type="button" class="pager-btn" data-page-prev>Previous</button>'
         '<span class="pager-pages" id="pager-pages"></span>'
         '<button type="button" class="pager-btn" data-page-next>Next</button></nav>')



# The browse toolbar is in the page from the first paint so nothing jumps when the
# script runs. Without scripting it would do nothing, so it is hidden for that case only.
BROWSE_NOJS = '<noscript><style>.finder,#cats,#clearall{display:none}</style></noscript>\n'

FREE_TOPIC = {"slug": "free", "label": "Free to read"}   # the /free/ page: the articles readers who are not signed in can open



def gate_note_html(arts):
    """The members panel above the grid. account.js used to insert it after the page had
    appeared, which dropped the whole grid 136px; it is written here instead and the CSS
    shows it only while html carries jpn-guest, which the head script sets before the
    first paint."""
    free = sum(1 for a in arts if a["slug"] in FREE_SLUGS)
    if not arts or free >= len(arts):
        return ""
    if free:
        lead = "{} of these {} articles {} free to read.".format(free, len(arts), "is" if free == 1 else "are")
    else:
        lead = "These articles are for members."
    return ('<div class="gate-note" data-gate-note><p><strong>{}</strong> Create a free account to read them all.</p>'
            '<button type="button" class="acct-go" data-acct-signup>Create a free account</button>'
            '<a class="more" href="/free/">Read the free articles</a></div>').format(esc(lead))


TOPIC_ROWS = 8   # how many topics the home page opens up, biggest first
FIRST_PAGE = 18  # the newest stories, already on the first page above


def topic_rows(arts, topics):
    """Below the newest stories: the biggest topics, each with a picture and three stories nobody has just seen.
    The three are spread across that topic's whole archive, so older stories come back into view."""
    used, out = {a["slug"] for a in arts[:FIRST_PAGE]}, []
    for t in topics[:TOPIC_ROWS]:
        pool = [a for a in t["arts"] if a["slug"] not in used]
        main = [a for a in pool if a["tags"][0]["slug"] == t["slug"]]
        pool = main if len(main) >= 3 else pool
        pick = [pool[len(pool) * k // 3] for k in range(3)] if len(pool) >= 3 else []
        if not pick or not pick[0]["image"]:
            continue
        used.update(a["slug"] for a in pick)
        lead = pick[0]
        out.append('<section class="tr"><h3 class="tr-h"><a href="/tags/{s}/">{l}</a></h3>'
                   '<a class="tr-lead" href="{u}"><img src="{i}"{ss} sizes="(max-width: 599px) 112px, (max-width: 900px) 46vw, 270px" alt="" width="1000" height="666" '
                   'loading="lazy" decoding="async"><span>{t}</span></a><ul>{more}</ul></section>'.format(
                       s=t["slug"], l=esc(t["label"]), u=url_of(lead), i=esc(asset(lead.get("thumb") or lead["image"])),
                       ss=srcset(lead.get("thumb") or lead["image"], 1000), t=esc(lead["title"]),
                       more="".join('<li><a href="{}">{}</a></li>'.format(url_of(a), esc(a["title"])) for a in pick[1:])))
    if not out:
        return ""
    return ('<section class="wrap by-topic" data-browse-hide aria-labelledby="by-topic-h"><h2 class="sec-h" id="by-topic-h">By topic</h2>'
            '<div class="tr-grid">{}</div></section>').format("".join(out))


def saved_page():
    main = ('<section class="banner"><div class="wrap"><h1 class="intro">Saved</h1></div></section>\n<div class="wrap saved">'
            '<p class="saved-note" id="saved-note" hidden>Kept in this browser, on this device.</p>'
            '<ul class="gallery found" id="saved"></ul>'
            '<div class="empty" id="saved-none" hidden><p class="empty-h">No saved stories yet</p>'
            '<p class="empty-p">Press the bookmark on any story to keep it here.</p><a class="more" href="/">See the latest stories</a></div></div>')
    return page("/saved/", main, title="Saved", current="/saved/", wide=True, desc="The stories you have saved on this device.",
                head_extra='<meta name="robots" content="noindex">\n')


def gallery_page(arts, topics=(), topic=None, teens=0):
    """The home page (topic is None) or the page for one topic."""
    if arts:
        body = '{gate}<ul class="gallery"{allfree}>{}</ul>{empty}'.format(
            "".join(card(a, first=(i == 0), at=i) for i, a in enumerate(arts)), gate=gate_note_html(arts), empty=EMPTY_STATE,
            allfree=" data-all-free" if ALL_FREE else "")
    else:
        body = '<p class="empty">The first article is coming soon.</p>'
    sheets = ""
    if topic:
        banner = '<section class="banner"><div class="wrap"><h1 class="intro">{}</h1></div></section>\n'.format(esc(topic["label"]))
    else:
        # one line for a first-time visitor saying what the site is (CSS shows it to guests only)
        # the picture is three real pages of one of the site's own worksheets (tools note in the README)
        banner = ('<div class="wrap"><p class="home-line"><b>Real news, rewritten for English learners.</b> '
                  'Every story comes at three levels, with a lesson and a worksheet.</p></div>\n')
        sheets = topic_rows(arts, topics) + ('<aside class="wrap sheets"><div class="sheets-in"><p>A printable worksheet comes with every story.</p>'
                  '<img src="/worksheets-fan.webp" width="900" height="684" loading="lazy" decoding="async" '
                  'alt="Three pages of a johnplusnews worksheet: key words, the article and the exercises."></div></aside>')
    main = ('{banner}<div class="wrap">{browse}{body}{pager}</div>\n{sheets}<script>{js}</script>').format(
                banner=banner, sheets=sheets, body=body, js=BROWSE_JS, pager=PAGER,
                browse=browse_html(topics, topic["slug"] if topic else None, total=len(arts),
                                   heading=("All stories" if topic else "Latest stories"),
                                   tag=("h2" if topic else "h1")))
    if topic is FREE_TOPIC:
        return page("/free/", main, title=topic["label"], current="/", wide=True,
                    desc="The articles on johnplusnews that anyone can read, with no account needed.",
                    image=(arts[0]["image"] if arts else "") or None, head_extra=BROWSE_NOJS)
    if topic:
        return page("/tags/{}/".format(topic["slug"]), main, title=topic["label"], current="/", wide=True,
                    desc="{} articles for English learners on johnplusnews.".format(topic["label"]),
                    image=(arts[0]["image"] if arts else "") or None, head_extra=BROWSE_NOJS)
    return page("/", main, current="/", desc=SITE["tagline"], image=(arts[0]["image"] if arts else "") or None, wide=True,
                head_extra=BROWSE_NOJS)


def teens_card(a, featured=False):
    cat = a["category"]
    if a["image"]:
        thumb = '<img src="{}"{} sizes="(max-width: 700px) 92vw, (max-width: 1100px) 46vw, 370px" alt="{}" width="1000" height="666" loading="lazy" decoding="async">'.format(
            esc(asset(a.get("thumb") or a["image"])), srcset(a.get("thumb") or a["image"], 1000), esc(a["image_alt"]))
    else:
        thumb = '<span class="blank">{}</span>'.format(esc(cat))
    feat = '<span class="feat">Featured</span>' if featured else ""
    return (
        '<li class="card tcard" data-cat="{cs}" data-q="{q}"{free}><div class="thumb">{thumb}</div>'
        '<p class="meta"><span class="lvl">{cat}</span>{feat}</p>'
        '<h2><a href="{url}">{title}</a></h2><p class="sub">{summary}</p></li>'
    ).format(cs=tag_slug(cat), cat=esc(cat), feat=feat, thumb=thumb, url=url_of(a), title=esc(a["title"]), summary=esc(a["summary"]),
             q=esc(search_text(a)), free=' data-free="1"' if a["slug"] in FREE_SLUGS else "")


TEENS_CATEGORIES = ["School life", "Games & online life", "Music & style", "Science & making", "Places & people", "Sport", "TV, film & fandom", "Language & memes", "Hobbies"]


def teens_page(teens):
    """The Teens collection: a compact hero, then every published story in one grid (the first three are marked Featured)."""
    cats = [c for c in TEENS_CATEGORIES if any(a["category"] == c for a in teens)]
    cats += sorted({a["category"] for a in teens if a["category"] and a["category"] not in cats})
    chips = ('<nav class="chips" id="cats" role="group" aria-label="Topics">'
             '<button type="button" class="chip" data-cat="all" aria-pressed="true">All topics</button>' + "".join(
                 '<button type="button" class="chip" data-cat="{}" aria-pressed="false">{}</button>'.format(tag_slug(c), esc(c)) for c in cats)
             + '</nav>')
    grid = "".join(teens_card(a, i < 3) for i, a in enumerate(teens))
    main = (
        '<section class="banner teens-hero"><div class="wrap">'
        '<p class="eyebrow">Teens</p>'
        '<h1 class="teens-h">Stories worth talking about.</h1>'
        '<p class="teens-copy">Sport, TV, games, music, school, science and the things that make everyday life interesting. '
        'Pick a story, choose your English level and see where the conversation goes.</p>'
        '<p class="teens-small">For learners aged 12 to 18. Every story comes in Core, Intermediate and Advanced English.</p>'
        '</div></section>\n'
        '<div class="wrap" id="stories">{browse}'
        '{gate}<ul class="gallery" id="tgrid"{allfree}>{grid}</ul>'
        '{empty}{pager}'
        '</div>\n<script>{js}</script>').format(
            browse=browse_html(chips=chips, total=len(teens), heading="All stories"), grid=grid, js=BROWSE_JS,
            gate=gate_note_html(teens), allfree=" data-all-free" if ALL_FREE else "",
            pager=PAGER, empty=EMPTY_STATE)
    return page("/teens/", main, title="Teens", current="/teens/", wide=True,
                desc="Stories worth talking about for English learners aged 12 to 18, at Core, Intermediate and Advanced levels.",
                image=(teens[0]["image"] if teens and teens[0]["image"] else "") or None, head_extra=BROWSE_NOJS)


def account_page(path, heading, kind, note):
    """My words and the teacher view: an empty shell that static/account.js fills in for the signed-in reader."""
    main = ('<div class="wrap"><h1 class="page-title">{}</h1><p class="acct-intro">{}</p>'
            '<div id="acct-root" data-page="{}"><noscript><p class="acct-note">This page needs JavaScript.</p></noscript></div></div>').format(heading, note, kind)
    # the teacher view is made of wide tables, so it gets the wide layout; My words is a reading list and stays narrow
    return page(path, main, title=heading, desc=note, wide=(kind == "teacher"), head_extra='<meta name="robots" content="noindex">\n')


def legal_page(path, title, body, desc):
    main = '<div class="wrap legal"><h1 class="page-title">{}</h1>{}</div>'.format(title, body)
    return page(path, main, title=title, desc=desc)


def about_page():
    """What the site is, how it is made and how to tell us we got something wrong.
    Everything here describes what the site actually does; nothing is claimed that is not true of it."""
    links = "".join(
        '<li><a href="{}" target="_blank" rel="noopener noreferrer"><span>{}</span><span aria-hidden="true">&rarr;</span></a></li>'.format(esc(url), label)
        for label, url in SITE["social"]
    )
    levels = "".join('<li><b>{}</b><span>{}</span></li>'.format(k.title(), LEVEL_HELP[k]) for k in ("core", "intermediate", "advanced"))
    contact = ('<p>The quickest way to reach us is <a href="mailto:{e}">{e}</a>.</p>'.format(e=esc(SITE["email"]))
               if SITE["email"] else
               '<p>You can reach us through the channels below. Please include a link to the article.</p>')
    main = ('<div class="wrap about">'
            '<h1 class="page-title">About</h1>'
            '<p class="about-lead">johnplusnews publishes real news stories rewritten for English learners, '
            'so that a learner can read about something worth talking about at a level that suits them.</p>'

            '<h2>Who makes it</h2>'
            '<p>johnplusnews is an independent English-learning publication, written and edited by John, '
            'an English teacher. It is part of johnplusenglish.</p>'

            '<h2 id="levels">The three levels</h2>'
            '<p>Every story is written three times. They tell the same story, with different English.</p>'
            '<ul class="levels-strip">{levels}</ul>'
            '<p>Choose a level with the buttons at the top of any article. The reading, the questions and the '
            'exercises all follow the level you choose.</p>'

            '<h2>Where the stories come from</h2>'
            '<p>Each article starts from a published report by a news organisation. The source is named and linked '
            'at the foot of every article, with its date, so you can read the original. We rewrite the story in our '
            'own words for learners; we do not republish anyone else\u2019s text.</p>'

            '<h2>How we use AI</h2>'
            '<p>We are open about this because it affects how much you should trust what you read.</p>'
            '<ul class="about-levels">'
            '<li><b>The writing</b> is drafted with AI assistance and then edited by John. Every article says so, under <b>About this article</b> at the foot of the page.</li>'
            '<li><b>The images</b> are generated for this site. They are illustrations, not photographs of the events '
            'reported. Where a story is about a '
            'real named person, the image does not claim to show them.</li>'
            '<li><b>The facts</b> are the part AI is worst at, so the figures, names and dates in an article should match '
            'the source we link to. If one does not, that is a mistake and we want to hear about it.</li>'
            '</ul>'

            '<h2>Highlighting and your account</h2>'
            '<p>Select any word or phrase while you read and press Highlight to mark it. Every story is free to read. '
            'A free account is optional: it keeps track of the stories you have read, and your highlights follow you '
            'between devices. The teacher who runs this site can see the articles you read and the words you '
            'highlight. Nobody else can.</p>'

            '<h2>Corrections</h2>'
            '<p>If something is wrong, please <a href="/contact/">tell us</a> and we will correct it.</p>'
            '{contact}'
            '<ul class="social">{links}</ul>'
            '</div>').format(levels=levels, links=links, contact=contact)
    return page("/about/", main, title="About", current="/about/",
                desc="Who makes johnplusnews, how the three reading levels work, where the stories come from and how AI is used.")


# The reader's saved level, applied the moment the headline and summary exist, before the first paint.
# The full tab script sits further down with the article text, so without this the page drew the
# Intermediate headline first and then swapped it, which made the top of every article jump.
# The tour button is in the page from the start (static/tour.js wires it up), so the bar does not grow
# a moment after the article appears and push the headline down.
# The site's own icons: solid two-tone shapes, ink plus the blue (class "a"), all drawn on one 24px grid
# with the same rounded corners. They mark the four lesson stages and the toolbar, so the pages carry a
# hand-made family in place of thin stock line icons. Keep any new icon in this style.
def _ico(body, size=22):
    return '<svg class="jico" viewBox="0 0 24 24" width="{0}" height="{0}" aria-hidden="true" focusable="false">{1}</svg>'.format(size, body)

ICONS = {
    # a lit bulb: ideas before reading
    "before": _ico('<path class="a" d="M12 2.5a6.5 6.5 0 0 0-3.8 11.8c.5.4.8 1 .8 1.6V16h6v-.1c0-.6.3-1.2.8-1.6A6.5 6.5 0 0 0 12 2.5z"/>'
                   '<rect x="9" y="17.4" width="6" height="2" rx="1"/><rect x="10.2" y="20.3" width="3.6" height="1.6" rx=".8"/>'),
    # an open book: one page ink, one page blue
    "read": _ico('<path d="M2.5 5.6c2.9-1.2 5.9-1 8.5.6v13.3c-2.6-1.6-5.6-1.8-8.5-.6z"/>'
                 '<path class="a" d="M21.5 5.6c-2.9-1.2-5.9-1-8.5.6v13.3c2.6-1.6 5.6-1.8 8.5-.6z"/>'),
    # a ticked box: checking what you understood
    "after": _ico('<rect class="a" x="3" y="3" width="18" height="18" rx="4.5"/>'
                  '<path d="M7.6 12.4l3 3 5.8-6.8" fill="none" stroke="#fff" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>'),
    # two speech bubbles: talking in pairs
    "speak": _ico('<path d="M2.5 5.5A2.5 2.5 0 0 1 5 3h8.5A2.5 2.5 0 0 1 16 5.5v4a2.5 2.5 0 0 1-2.5 2.5H8.2L4.6 14.8V12A2.5 2.5 0 0 1 2.5 9.5z"/>'
                  '<path class="a" stroke="#fff" stroke-width="1.6" stroke-linejoin="round" d="M9.5 12.6a2.5 2.5 0 0 1 2.5-2.5h7a2.5 2.5 0 0 1 2.5 2.5v3.6a2.5 2.5 0 0 1-2.1 2.5v2.8l-3.6-2.8H12a2.5 2.5 0 0 1-2.5-2.5z"/>'),
    # back: a blue disc with a white arrow
    "back": _ico('<circle class="a" cx="12" cy="12" r="10"/>'
                 '<path d="M12.6 7.6L8.2 12l4.4 4.4M8.6 12h7.6" fill="none" stroke="#fff" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"/>', 24),
    # help: a blue disc with a white question mark
    "help": _ico('<circle class="a" cx="12" cy="12" r="10"/>'
                 '<path d="M9.4 9.4a2.7 2.7 0 1 1 3.9 2.4c-.9.5-1.3 1-1.3 2v.3" fill="none" stroke="#fff" stroke-width="2.2" stroke-linecap="round"/>'
                 '<circle cx="12" cy="17.1" r="1.25" fill="#fff"/>', 22),
    # a sheet with a folded corner: the printed worksheet
    "sheet": _ico('<path d="M5.5 4A1.5 1.5 0 0 1 7 2.5h7.2L18.5 7v13A1.5 1.5 0 0 1 17 21.5H7A1.5 1.5 0 0 1 5.5 20z"/>'
                  '<path class="a" d="M14.2 2.5L18.5 7h-3a1.3 1.3 0 0 1-1.3-1.3z"/>'
                  '<path d="M8.6 11h6.8M8.6 14.2h6.8M8.6 17.4h4.2" fill="none" stroke="#fff" stroke-width="1.5" stroke-linecap="round"/>', 18),
}

TOUR_BTN = ('<button type="button" class="tourbtn" aria-label="How it works" title="How it works">'
            + ICONS["help"] + '<span>How it works</span></button>')

# Straight to the article for the chosen level, for readers who want the text first and the tasks after.
JUMP_LINK = ('<a class="ls-jump" href="#reading" aria-label="Jump to reading">' + _ico('<path class="a" d="M12 3a1.5 1.5 0 0 1 1.5 1.5v10.4l3.4-3.4a1.5 1.5 0 1 1 2.1 2.1l-6 6a1.5 1.5 0 0 1-2.1 0l-6-6a1.5 1.5 0 1 1 2.1-2.1l3.5 3.4V4.5A1.5 1.5 0 0 1 12 3z"/>', 18)
             + '<span>Read</span></a>')

EARLY_LEVEL_JS = (
    '(function(){var k="";try{k=location.hash.slice(1).toLowerCase()||localStorage.getItem("jpn_level")||""}catch(e){}'
    'var t=document.querySelector(\'[data-tabs] [role=tab][data-level="\'+k+\'"]\');if(!t||t.getAttribute("aria-selected")==="true")return;'
    '[].forEach.call(document.querySelectorAll("[data-tabs] [role=tab]"),function(x){x.setAttribute("aria-selected",x===t)});'
    'var h=document.querySelector(".article-head h1"),d=document.querySelector(".dek"),a=t.getAttribute("data-title"),b=t.getAttribute("data-sub");'
    'if(h&&a)h.textContent=a;if(d&&b)d.textContent=b})();'
)

TABS_JS = (
    '(function(){var r=document.querySelector("[data-tabs]");if(!r)return;'
    'var t=[].slice.call(r.querySelectorAll("[role=tab]"));'
    'function qlev(k){[].forEach.call(document.querySelectorAll("[data-qlevel]"),function(p){p.hidden=p.getAttribute("data-qlevel")!==k})}'
    'function show(k,save){var ok=t.some(function(x){return x.getAttribute("data-level")===k});if(!ok)return false;'
    't.forEach(function(x){var l=x.getAttribute("data-level"),on=l===k;x.setAttribute("aria-selected",on);'
    'x.tabIndex=on?0:-1;document.getElementById("v-"+l).hidden=!on;var q=document.getElementById("l-"+l);if(q){q.hidden=!on;var au=q.querySelector("audio");if(au&&!on&&!au.paused)au.pause()}'
    'if(on){var tt=x.getAttribute("data-title"),ss=x.getAttribute("data-sub"),h=document.querySelector(".article-head h1"),d=document.querySelector(".dek"),ml=document.querySelector(".metaleft");if(ml)ml.setAttribute("data-print-level",x.textContent);'
    'if(h&&tt)h.textContent=tt;if(d&&ss)d.textContent=ss;if(tt)document.title=tt+" | "+document.title.split(" | ").pop()}});'
    'qlev(k);'
    'if(save){try{localStorage.setItem("jpn_level",k)}catch(e){}try{history.replaceState(null,"","#"+k)}catch(e){}try{document.dispatchEvent(new CustomEvent("jpn:pref",{detail:{level:k}}))}catch(e){}}return true}'
    'var s="";try{s=localStorage.getItem("jpn_level")||""}catch(e){}'
    'if(!show(location.hash.slice(1).toLowerCase(),false))show(s,false);'
    't.forEach(function(x,i){x.addEventListener("click",function(){show(x.getAttribute("data-level"),true)});'
    'x.addEventListener("keydown",function(e){var n=e.key==="ArrowRight"?i+1:e.key==="ArrowLeft"?i-1:-1;'
    'if(n<0||n>=t.length)return;e.preventDefault();t[n].focus();show(t[n].getAttribute("data-level"),true)})});'
    'function ready(){var s=r.querySelector(\'[role=tab][aria-selected="true"]\');if(s)qlev(s.getAttribute("data-level"))}'
    'if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",ready);else ready();'
    'window.addEventListener("hashchange",function(){show(location.hash.slice(1).toLowerCase(),false)})})();'
)
LANG_JS = (
    '(function(){var pop=null;function close(){if(pop){pop.parentNode.removeChild(pop);pop=null}}'
    'function open(k){close();var d=document.createElement("div");d.className="kl-pop";d.setAttribute("role","note");'
    'var b=document.createElement("b");b.textContent=k.getAttribute("data-term");var t=document.createElement("span");t.className="kl-kind";t.textContent=k.getAttribute("data-kind");'
    'var s=document.createElement("span");s.textContent=k.getAttribute("data-meaning");d.appendChild(b);d.appendChild(t);d.appendChild(s);d.kl=k;document.body.appendChild(d);'
    'var r=k.getBoundingClientRect(),w=d.offsetWidth,x=Math.max(8,Math.min(window.pageXOffset+r.left,window.pageXOffset+document.documentElement.clientWidth-w-8));'
    'd.style.left=x+"px";d.style.top=(window.pageYOffset+r.bottom+6)+"px";pop=d}'
    'function fallback(t){var ta=document.createElement("textarea");ta.value=t;ta.setAttribute("readonly","");ta.style.position="fixed";ta.style.top="-1000px";document.body.appendChild(ta);ta.select();try{document.execCommand("copy")}catch(e){}document.body.removeChild(ta)}'
    'function copyText(t,done){if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(t).then(done,function(){fallback(t);done()})}else{fallback(t);done()}}'
    'function flash(el,text){if(!el||el.getAttribute("data-busy"))return;var old=el.textContent;el.setAttribute("data-busy","1");el.textContent=text;el.classList.add("kl-done");'
    'setTimeout(function(){el.textContent=old;el.classList.remove("kl-done");el.removeAttribute("data-busy")},1200)}'
    'var KEY="jpn_kl_blur";function blurOn(){try{return localStorage.getItem(KEY)==="1"}catch(e){return false}}'
    'function applyBlur(on){[].slice.call(document.querySelectorAll(".kl-box")).forEach(function(b){b.classList.toggle("kl-blur",on);'
    'var t=b.querySelector(".kl-toggle");if(t){t.textContent=on?"Show meanings":"Hide meanings";t.setAttribute("aria-pressed",on?"true":"false")}'
    'var n=b.querySelector(".kl-note");if(n)n.textContent=on?"Tap an item to reveal its meaning":"";'
    'if(!on)[].slice.call(b.querySelectorAll(".kl-m.kl-show")).forEach(function(m){m.classList.remove("kl-show")})})}'
    'applyBlur(blurOn());'
    'document.addEventListener("click",function(e){var q=function(sel){return e.target.closest?e.target.closest(sel):null};'
    'var tg=q(".kl-toggle");if(tg){var on=!blurOn();try{localStorage.setItem(KEY,on?"1":"0")}catch(x){}applyBlur(on);return}'
    'var c=q(".kl-copy");if(c){var box=c.closest(".kl-box"),lines=[].slice.call(box.querySelectorAll(".kl-row")).map(function(r){return r.getAttribute("data-line")});copyText(lines.join("\\n"),function(){flash(c,"Copied")});return}'
    'var row=q(".kl-row");if(row){if(row.closest(".kl-box").classList.contains("kl-blur"))row.querySelector(".kl-m").classList.toggle("kl-show");return}'
    'var k=q(".kl");if(!k){if(!q(".kl-pop"))close();return}'
    'if(pop&&pop.kl===k)close();else open(k)});'
    'document.addEventListener("keydown",function(e){if(e.key==="Escape")close();'
    'else if((e.key==="Enter"||e.key===" ")&&e.target.classList&&(e.target.classList.contains("kl")||e.target.classList.contains("kl-row"))){e.preventDefault();'
    'if(e.target.classList.contains("kl-row"))e.target.click();else if(pop&&pop.kl===e.target)close();else open(e.target)}});'
    'window.addEventListener("resize",close)})();'
)
FONTS = [("default", "Newsreader"), ("outfit", "Outfit")]

# Runs in <head> before the page paints: applies the reader's saved font. Newsreader is the
# default and Outfit the one alternative; both are hosted here.
HEAD_JS = (
    '<script>(function(){try{localStorage.removeItem("jpn_font")}catch(e){}})();</script>\n'
)

FONT_JS = (
    '(function(){var b=document.getElementById("fbtn"),m=document.getElementById("fmenu"),c=document.getElementById("fcur");if(!b||!m)return;'
    'var o=[].slice.call(m.querySelectorAll("[role=option]"));'
    'function sel(k,save){var f=o.filter(function(x){return x.getAttribute("data-font")===k})[0]||o[0];k=f.getAttribute("data-font");'
    'o.forEach(function(x){x.setAttribute("aria-selected",x===f)});c.textContent=f.getAttribute("data-short")||f.firstChild.textContent;'
    'if(k==="default")document.documentElement.removeAttribute("data-font");'
    'else{document.documentElement.setAttribute("data-font",k)}'
    'if(save){try{localStorage.setItem("jpn_font",k)}catch(e){}try{document.dispatchEvent(new CustomEvent("jpn:pref",{detail:{font:k}}))}catch(e){}}}'
    'function open(){m.hidden=false;b.setAttribute("aria-expanded","true");'
    '(o.filter(function(x){return x.getAttribute("aria-selected")==="true"})[0]||o[0]).focus()}'
    'function close(back){m.hidden=true;b.setAttribute("aria-expanded","false");if(back)b.focus()}'
    'var s="";try{s=localStorage.getItem("jpn_font")||""}catch(e){}sel(s,false);'
    'window.jpnFontSet=function(k){sel(k,false)};'
    'b.addEventListener("click",function(){m.hidden?open():close(true)});'
    'b.addEventListener("keydown",function(e){if(e.key==="ArrowDown"){e.preventDefault();open()}});'
    'o.forEach(function(x,i){x.addEventListener("click",function(){sel(x.getAttribute("data-font"),true);close(true)});'
    'x.addEventListener("keydown",function(e){var k=e.key;'
    'if(k==="ArrowDown"){e.preventDefault();o[Math.min(i+1,o.length-1)].focus()}'
    'else if(k==="ArrowUp"){e.preventDefault();o[Math.max(i-1,0)].focus()}'
    'else if(k==="Home"){e.preventDefault();o[0].focus()}else if(k==="End"){e.preventDefault();o[o.length-1].focus()}'
    'else if(k==="Enter"||k===" "){e.preventDefault();sel(x.getAttribute("data-font"),true);close(true)}'
    'else if(k==="Escape"||k==="Tab"){close(k==="Escape")}})});'
    'document.addEventListener("click",function(e){if(!m.hidden&&!e.target.closest(".fdrop"))close(false)})})();'
)

CHECK_ICON = ('<svg class="chk" viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5" '
              'fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>')
CHEVRON_ICON = ('<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path d="M6 9l6 6 6-6" fill="none" '
                'stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>')


STUDY_JS = (
    '(function(){function init(){var s=document.querySelector(".study-tools");if(!s)return;'
    'var rows=[].slice.call(s.querySelectorAll(":scope > .qs-group > details.qs"));'
    'rows.forEach(function(d){d.addEventListener("toggle",function(){'
    'if(!d.open)return;rows.forEach(function(o){if(o!==d&&o.open)o.open=false})})});'
    # a shared link should land on the section it names, not near it
    'function openFromHash(){var id=location.hash.slice(1);if(!id)return;'
    'var t=document.getElementById(id);if(!t)return;'
    'if(t.tagName==="DETAILS"){t.open=true;rows.forEach(function(o){if(o!==t)o.open=false})}'
    'setTimeout(function(){t.scrollIntoView({block:"start"})},40)}'
    'window.addEventListener("hashchange",openFromHash);openFromHash()}'
    'if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",init);else init()})();'
)


PRINT_JS = (
    '(function(){var b=document.getElementById("pdfbtn"),m=document.getElementById("pmenu"),go=document.getElementById("pdfgo");if(!b||!m)return;var old="";'
    'var root=document.documentElement,opts=[].slice.call(m.querySelectorAll("[data-pdf]"));'
    # the choice is remembered, so a teacher who always wants the answer key sets it once
    'function apply(save){var s={};opts.forEach(function(o){var k=o.getAttribute("data-pdf"),on=o.getAttribute("aria-checked")==="true";s[k]=on;'
    'if(k==="key")root.classList.toggle("pdf-key",on);else root.classList.toggle("pdf-no-"+k,!on)});'
    'if(save){try{localStorage.setItem("jpn_pdf",JSON.stringify(s))}catch(e){}}}'
    'try{var was=JSON.parse(localStorage.getItem("jpn_pdf")||"{}");opts.forEach(function(o){var k=o.getAttribute("data-pdf");'
    'if(Object.prototype.hasOwnProperty.call(was,k))o.setAttribute("aria-checked",was[k]?"true":"false")})}catch(e){}'
    'apply(false);'
    'function open(){m.hidden=false;b.setAttribute("aria-expanded","true");opts[0].focus()}'
    'function close(back){m.hidden=true;b.setAttribute("aria-expanded","false");if(back)b.focus()}'
    'b.addEventListener("click",function(){m.hidden?open():close(true)});'
    'b.addEventListener("keydown",function(e){if(e.key==="ArrowDown"){e.preventDefault();open()}});'
    'opts.forEach(function(x,i){x.addEventListener("click",function(){x.setAttribute("aria-checked",x.getAttribute("aria-checked")==="true"?"false":"true");apply(true)});'
    'x.addEventListener("keydown",function(e){var k=e.key;'
    'if(k==="ArrowDown"){e.preventDefault();(opts[i+1]||go).focus()}'
    'else if(k==="ArrowUp"){e.preventDefault();(opts[i-1]||b).focus()}'
    'else if(k==="Escape"){e.preventDefault();close(true)}})});'
    'go.addEventListener("keydown",function(e){if(e.key==="Escape"){e.preventDefault();close(true)}'
    'else if(e.key==="ArrowUp"){e.preventDefault();opts[opts.length-1].focus()}});'
    'go.addEventListener("click",function(){close(false);window.print()});'
    'document.addEventListener("click",function(e){if(!m.hidden&&!e.target.closest(".pdrop"))close(false)});'
    'var shut=[];window.addEventListener("beforeprint",function(){shut=[].slice.call(document.querySelectorAll("details.qs,details.kl-box,details.hl-item")).filter(function(d){return!d.open});shut.forEach(function(d){d.open=true});old=document.title;var h=document.querySelector(".article-head h1"),'
    'l=document.querySelector(".metaleft"),lv=l&&l.getAttribute("data-print-level");if(h)document.title=h.textContent+(lv?" ("+lv+")":"")});'
    'window.addEventListener("afterprint",function(){shut.forEach(function(d){d.open=false});shut=[];if(old)document.title=old})})();'
)

PDF_ICON = ('<svg viewBox="0 0 24 24" width="14" height="14" aria-hidden="true"><path d="M12 4v11M7 11l5 5 5-5M5 20h14" fill="none" '
            'stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>')


PDF_OPTS = [("photo", "Photo", True), ("qs", "Questions", True), ("ex", "Exercises", True), ("key", "Answer key", False)]


def pdf_picker():
    """Save as PDF, with a short list of what to leave in. A teacher printing a worksheet rarely
    wants the same page as a reader: the answer key starts off, everything else starts on."""
    items = "".join(
        '<li><button type="button" class="popt" role="switch" data-pdf="{k}" aria-checked="{a}">'
        '<span>{label}</span>{chk}</button></li>'.format(k=k, a="true" if on else "false", label=label, chk=CHECK_ICON)
        for k, label, on in PDF_OPTS)
    return ('<div class="pdfpick"><div class="pdrop">'
            '<button type="button" class="pdfbtn" id="pdfbtn" aria-haspopup="true" aria-expanded="false" '
            'aria-label="Save this article as a PDF">{icon}<span>PDF</span>{chev}</button>'
            '<div class="pmenu" id="pmenu" hidden>'
            '<p class="pmenu-h" id="pmenu-h">Put in the PDF</p>'
            '<ul class="pmenu-list" aria-labelledby="pmenu-h">{items}</ul>'
            '<button type="button" class="pmenu-go" id="pdfgo">Save as PDF</button>'
            '</div></div></div>').format(icon=PDF_ICON, chev=CHEVRON_ICON, items=items)


TIMER_ICON = ('<svg viewBox="0 0 24 24" width="14" height="14" aria-hidden="true">'
              '<circle cx="12" cy="13" r="7.5" fill="none" stroke="currentColor" stroke-width="2"/>'
              '<path d="M12 9.5V13l2.5 1.5M9.5 3h5" fill="none" stroke="currentColor" stroke-width="2" '
              'stroke-linecap="round" stroke-linejoin="round"/></svg>')


def tools_html(timer=False):
    """The small controls at the top right of an article: save as PDF, and the classroom
    timer, which only floats over the page once it is actually counting. The reading-font
    picker was removed in November 2026: the site is set in Newsreader and that is that."""
    slot = ('<div class="timerpick" id="timerslot"></div>') if timer else ""
    return '<div class="tools">{}{}</div>'.format(pdf_picker(), slot)


def font_picker():
    items = "".join(
        '<li role="option" class="fo-{k}" data-font="{k}" data-short="{short}" aria-selected="{sel}" tabindex="-1"><span>{label}</span>{chk}</li>'
        .format(k=k, sel="true" if k == "default" else "false", label=label, short=label.split()[0], chk=CHECK_ICON)
        for k, label in FONTS)
    return ('<div class="fontpick"><div class="fdrop">'
            '<button type="button" class="fbtn" id="fbtn" aria-haspopup="listbox" aria-expanded="false" aria-labelledby="flab fcur">'
            '<span class="flab" id="flab">Font</span><span id="fcur">Georgia</span>{}</button>'
            '<ul class="fmenu" id="fmenu" role="listbox" aria-labelledby="flab" hidden>{}</ul></div></div>'
            ).format(CHEVRON_ICON, items)


def timer_script():
    """The classroom timer lives in static/timer.js; the version in the address makes browsers fetch a changed copy."""
    f = STATIC / "timer.js"
    if not f.exists():
        return ""
    return '<script src="/timer.js?v={}" defer></script>\n'.format(hashlib.md5(f.read_bytes()).hexdigest()[:8])


def motion_scripts(article=False):
    """Smooth scroll and scroll reveals on every page. The headline slide-in is gone (John, 2026-12-02:
    the title slid up after a delay), so GSAP and SplitText (80KB) are no longer loaded on articles.
    Every one of these is deferred: the page is finished before any of them runs."""
    out = versioned("vendor/lenis.min.js") + versioned("motion.js")
    return out


def versioned(name):
    f = STATIC / name
    if not f.exists():
        return ""
    return '<script src="/{}?v={}" defer></script>\n'.format(name, hashlib.md5(f.read_bytes()).hexdigest()[:8])


# Visitor counts: the site code from goatcounter.com (the "abc" in abc.goatcounter.com). Empty means no counter.
# GoatCounter sets no cookies and stores no personal data, so the site needs no cookie banner.
GOATCOUNTER = "johnplusnews"


def goatcounter_script():
    if not GOATCOUNTER:
        return ""
    return ('<script data-goatcounter="https://{}.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>\n'
            .format(GOATCOUNTER))


def accounts_on():
    """Accounts are on when static/config.js names a Supabase project."""
    f = STATIC / "config.js"
    return f.exists() and bool(re.search(r'url:\s*"https?://[^"]+"', f.read_text(encoding="utf-8")))


# Runs in <head> before the page paints, so a reader who is not signed in never sees the locked articles flash up.
GUEST_JS = ('<script>try{if(!localStorage.getItem("jpn_session"))document.documentElement.classList.add("jpn-guest")}catch(e){document.documentElement.classList.add("jpn-guest")}'
            'setTimeout(function(){if(!window.jpnGateReady)document.documentElement.classList.remove("jpn-guest")},6000)</script>\n')   # fail open: if the sign-in script never runs, show everything


def account_scripts():
    """Sign-in lives in static/account.js and does nothing until static/config.js names a Supabase project.
    gloss.js first: account.js reads window.JPNGloss for the My words definitions."""
    return versioned("config.js") + (versioned("gloss.js") if WORDS_ON else "") + versioned("account.js")


def gloss_script():
    """Shared word look-ups (static/gloss.js), used by the highlighter and by
    My words. Must load BEFORE both, since they read window.JPNGloss."""
    if not WORDS_ON:
        return ""
    f = STATIC / "gloss.js"
    if not f.exists():
        return ""
    return '<script src="/gloss.js?v={}" defer></script>\n'.format(hashlib.md5(f.read_bytes()).hexdigest()[:8])


def highlight_script():
    """The highlighter lives in static/highlight.js; the version in the address makes browsers fetch a changed copy."""
    f = STATIC / "highlight.js"
    if not f.exists():
        return ""
    return '<script src="/highlight.js?v={}" defer></script>\n'.format(hashlib.md5(f.read_bytes()).hexdigest()[:8])


CORE_STARTERS = {
    "before": ["I'd choose ... because ...", "For me, ...", "I think ... because ..."],
    "after": ["I think ... because ...", "One reason is ...", "For me, ..."],
}


def question_row(key, qs, level="", teens=False):
    """A quiet, closed-by-default row. Opens to a numbered list; the PDF prints it open.
    With a level, the row belongs to that reading tab and is shown only while it is open."""
    label = "Warm up" if teens and key == "before" else dict(QUESTION_SETS)[key]
    at = ' data-qlevel="{}"'.format(level.lower()) if level else ""
    # nobody has to disclose their own health, money or bad experiences to join in
    note = ('<p class="qs-note">You can talk about people in general instead of yourself, '
            'and you can pass on any question.</p>') if key == "after" else ""
    # Core readers get optional sentence starters, kept outside the numbered questions
    help_ = ""
    if level.lower() == "core":
        starters = CORE_STARTERS["before" if key == "before" else "after"]
        help_ = '<p class="qs-help"><b>Sentence help (optional):</b> {}</p>'.format(" &middot; ".join(esc(x) for x in starters))
    ident = ' id="discussion"' if key == "after" and (not level or level.lower() == "core") else ""
    return ('<details class="qs qs-{key}"{at}{op}{ident}><summary><span class="qs-label">{label}</span>'
            '<span class="qs-count">{n} question{s}</span>{chev}</summary><ol>{items}</ol>{help}{note}</details>'
            ).format(key=key, label=label, at=at, ident=ident, op=" open" if teens and key == "after" else "", n=len(qs), s="" if len(qs) == 1 else "s", chev=CHEVRON_ICON,
                     items="".join("<li>{}</li>".format(inline(q)) for q in qs), help=help_, note=note)


def questions_html(a, key):
    """The shared set, or one row per reading level when the article has graded questions.
    The row for the level a reader lands on is the only one not hidden, so the page is right
    before any JavaScript runs."""
    per = a["questions"].get("levels") or {}
    graded = [(v["level"], per.get(v["level"], {}).get(key) or []) for v in a["versions"]]
    if any(qs for _, qs in graded):
        open_level = a["versions"][default_index(a["versions"])]["level"]
        out = []
        for level, qs in graded:
            if not qs:
                continue
            row = question_row(key, qs, level, a["teens"])
            out.append(row if level == open_level else row.replace("<details ", "<details hidden ", 1))
        rows = "".join(out)
    else:
        qs = a["questions"].get(key) or []
        if not qs:
            return ""
        rows = question_row(key, qs, "", a["teens"])
    # "Before you read" sits alone above the article, in a panel of its own
    return '<div class="qs-group">{}</div>'.format(rows) if key == "before" else rows



EX_LEAD = {
    "gap": ("Complete the sentences",
            "Drag a word into each gap, or tap a word and then tap a gap. "
            "Tap a filled gap to put the word back. Two words are not needed."),
    "match": ("Match the meaning",
              "Choose the meaning of each word or phrase as it is used in the article."),
    "verb": ("Put the verb in the right form", "Write the correct form of the verb in brackets."),
    "word": ("Make the right word", "Use the word in brackets to make a word that fits the gap."),
    "tfn": ("True, false or not given",
            "Choose <b>Not given</b> if the article does not say, even when you think "
            "the statement is probably true."),
}
EX_ACTIONS = ('<div class="ex-actions"><button type="button" class="ex-btn" data-check>Check answers</button>'
              '<button type="button" class="ex-btn ex-ghost" data-show>Show answers</button>'
              '<button type="button" class="ex-btn ex-ghost" data-reset>Try again</button>'
              '<span class="ex-score" role="status"></span></div>')
EX_TOTAL = ('<section class="ex-total"><div class="ex-total-head"><h3 class="ex-h">Your score</h3>'
            '<p class="ex-lead">Do all four, then add them up.</p></div>'
            '<div class="ex-total-actions">'
            '<button type="button" class="ex-btn ex-big" data-total>Total my score</button>'
            '<button type="button" class="ex-btn ex-ghost" data-resetall>Start all four again</button></div>'
            '<div class="ex-total-out" role="status" hidden>'
            '<div class="ex-total-num"><b data-total-right>0</b><span>out of <b data-total-all>0</b></span></div>'
            '<ul class="ex-total-list" data-total-list></ul>'
            '<p class="ex-total-msg" data-total-msg></p></div></section>')
EX_TFN_OPTS = [("T", "True"), ("F", "False"), ("N", "Not given")]


EX_TAB = {"gap": "Vocabulary", "match": "Meanings", "verb": "Verb forms", "word": "Word forms", "tfn": "Understanding"}


def ex_block(n, kind, body, level=""):
    head, lead = EX_LEAD[kind]
    k = "grammar" if kind in ("verb", "word") else kind
    return ('<section class="ex-block" data-ex="{k}" id="task-{lv}-{k}" role="tabpanel" '
            'aria-labelledby="tab-{lv}-{k}"{hid}><h3 class="ex-h">{n}. {h}</h3>'
            '<p class="ex-lead">{l}</p>{body}{a}</section>').format(
                k=k, lv=level, hid="" if n == 1 else " hidden", n=n, h=esc(head), l=lead,
                body=body, a=EX_ACTIONS)


def ex_nav(level, kinds):
    """One task at a time, with the four of them listed above. The print view shows them all."""
    tabs = "".join(
        '<button type="button" role="tab" id="tab-{lv}-{k}" aria-controls="task-{lv}-{k}" '
        'aria-selected="{sel}" tabindex="{tab}" data-task="{k}">{label}</button>'.format(
            lv=level, k=("grammar" if kind in ("verb", "word") else kind), label=esc(EX_TAB[kind]),
            sel="true" if i == 0 else "false", tab="0" if i == 0 else "-1")
        for i, kind in enumerate(kinds))
    tabs += ('<button type="button" role="tab" id="tab-{lv}-total" aria-controls="task-{lv}-total" '
             'aria-selected="false" tabindex="-1" data-task="total">Your score</button>').format(lv=level)
    return '<div class="ex-nav" role="tablist" aria-label="Practice tasks">{}</div>'.format(tabs)


def ex_gap(data):
    words = sorted({i["a"] for i in data["items"]} | set(data.get("extra") or []), key=str.lower)
    bank = "".join('<button type="button" class="ex-chip" draggable="true" data-w="{w}">{w}</button>'.format(w=esc(w))
                   for w in words)
    rows = []
    for i, item in enumerate(data["items"], 1):
        before, after = item["s"].split("____", 1)
        rows.append('<li>{b}<button type="button" class="ex-gap" data-a="{a}" aria-label="Gap {i}, empty">'
                    '</button>{af}</li>'.format(b=esc(before), a=esc(item["a"]), i=i, af=esc(after)))
    return ('<div class="ex-bank" data-bank>{bank}</div><ol class="ex-list">{rows}</ol>'
            ).format(bank=bank, rows="".join(rows))


def match_order(seed, pairs):
    """The order the meanings are listed in: a fixed shuffle, so the page, the printed list
    and its answer key all agree about which letter belongs to which meaning."""
    return sorted(range(len(pairs)),
                  key=lambda i: hashlib.md5((seed + "|" + pairs[i]["t"]).encode("utf-8")).hexdigest())


def ex_match(pairs, seed=""):
    """The meanings are listed in a shuffled order, so the first term is not answered by the
    first option. The order is settled by a hash, so it is the same in the page and the PDF,
    and the answer travels as the pair's own number rather than its position in the list."""
    order = match_order(seed, pairs)
    opts = "".join('<option value="{}">{}</option>'.format(i, esc(pairs[i]["d"])) for i in order)
    rows = "".join('<li><span class="ex-term">{t}</span>'
                   '<span class="ex-write"></span>'
                   '<select class="ex-sel" data-a="{i}" aria-label="Meaning of {t}">'
                   '<option value="">Choose a meaning</option>{o}</select></li>'.format(
                       t=esc(p["t"]), i=i, o=opts) for i, p in enumerate(pairs))
    # On paper the dropdown is no use, so the meanings are also laid out as a lettered list
    # and each term gets a line to write its letter on. Screen hides both.
    key = "".join('<li><b>{L}</b> {d}</li>'.format(L=chr(65 + n), d=esc(pairs[i]["d"]))
                  for n, i in enumerate(order))
    return ('<ol class="ex-list ex-match">{rows}</ol>'
            '<p class="ex-write-hint">Write the letter of the meaning next to each word.</p>'
            '<ul class="ex-key">{key}</ul>').format(rows=rows, key=key)


def ex_grammar(data):
    rows = []
    for item in data["items"]:
        before, after = item["s"].split("____", 1)
        width = max(len(x) for x in item["a"].split("|")) + 2
        rows.append('<li>{b}<input type="text" class="ex-in" size="{w}" autocomplete="off" autocapitalize="off" '
                    'spellcheck="false" data-a="{a}" aria-label="Answer for {c}">{af} '
                    '<span class="ex-cue">({c})</span></li>'.format(
                        b=esc(before), w=width, a=esc(item["a"]), af=esc(after), c=esc(item["cue"])))
    return '<ol class="ex-list">{}</ol>'.format("".join(rows))


def ex_tfn(items):
    rows = []
    for item in items:
        opts = "".join('<button type="button" class="ex-opt" data-v="{v}" aria-pressed="false">{l}</button>'.format(v=v, l=l)
                       for v, l in EX_TFN_OPTS)
        why = ('<p class="ex-why" hidden>{}</p>'.format(esc(item["why"])) if item.get("why") else "")
        rows.append('<li><span class="ex-stmt">{s}</span><span class="ex-tfn" data-a="{a}" role="group" '
                    'aria-label="True, false or not given">{o}</span>{w}</li>'.format(
                        s=esc(item["s"]), a=esc(item["a"]), o=opts, w=why))
    return '<ol class="ex-list ex-tfns">{}</ol>'.format("".join(rows))


def ex_answers(d, seed):
    """The answers to the four tasks, as a block the reader can ask for in the PDF menu.
    Never shown on screen: a learner working through the exercises has Check answers for that."""
    g = d["grammar"]
    letters = {i: chr(65 + pos) for pos, i in enumerate(match_order(seed, d["match"]))}
    rows = [
        (EX_LEAD["gap"][0], [it["a"] for it in d["gap"]["items"]]),
        (EX_LEAD["match"][0], ["{} = {}".format(p["t"], letters[i]) for i, p in enumerate(d["match"])]),
        (EX_LEAD[g["kind"]][0], [it["a"].replace("|", " or ") for it in g["items"]]),
        (EX_LEAD["tfn"][0], [dict(EX_TFN_OPTS)[it["a"]] for it in d["tfn"]]),
    ]
    items = "".join(
        '<li><b>{h}</b><span>{ans}</span></li>'.format(
            h=esc(head), ans=" &middot; ".join("{} {}".format(i, esc(x)) for i, x in enumerate(answers, 1)))
        for head, answers in rows)
    return '<section class="ex-ans"><h3 class="ex-h">Answer key</h3><ol class="ex-ans-list">{}</ol></section>'.format(items)


def exercises_html(a):
    """Four tasks per reading level, from content/exercises/<slug>.json. The panels follow
    the level tabs, so a reader only ever sees the set for the version they are reading."""
    ex = a.get("exercises")
    if not ex:
        return ""
    panels = []
    for v in a["versions"]:
        key = v["level"].lower()
        d = ex.get(key)
        if not d:
            continue
        g = d["grammar"]
        panels.append('<div class="ex-level" data-ex-level="{k}"{hid}>{nav}{a}{b}{c}{e}{tot}</div>'.format(
            k=key, hid="" if v is a["versions"][default_index(a["versions"])] else " hidden",
            nav=ex_nav(key, ["gap", "match", g["kind"], "tfn"]),
            a=ex_block(1, "gap", ex_gap(d["gap"]), key), b=ex_block(2, "match", ex_match(d["match"], a["slug"] + key), key),
            c=ex_block(3, g["kind"], ex_grammar(g), key), e=ex_block(4, "tfn", ex_tfn(d["tfn"]), key),
            tot=EX_TOTAL.replace('<section class="ex-total">',
                                 '<section class="ex-total" id="task-{lv}-total" role="tabpanel" aria-labelledby="tab-{lv}-total" hidden>'.format(lv=key))
                + ex_answers(d, a["slug"] + key)))
    if not panels:
        return ""
    return ('<details class="qs qs-ex" id="exercises"><summary><span class="qs-label">Exercises</span>'
            '<span class="qs-count">4 exercises</span>{chev}</summary>'
            '<div class="ex-wrap">{p}</div></details>').format(chev=CHEVRON_ICON, p="".join(panels))


def exercises_script(a):
    f = STATIC / "exercises.js"
    if not a.get("exercises") or not f.exists():
        return ""
    return '<script src="/exercises.js?v={}" defer></script>\n'.format(
        hashlib.md5(f.read_bytes()).hexdigest()[:8])


def activity_html(a):
    """One practical task, the same at every level, shown in the open after the questions."""
    text = (a["questions"].get("activity") or "").strip()
    if not text:
        return ""
    paras = "".join("<p>{}</p>".format(inline(x.strip())) for x in re.split(r"\n\s*\n", text) if x.strip())
    return '<section class="act"><h3 class="act-h">Try it</h3>{}</section>'.format(paras)


def highlights_rows(a):
    """One row per reading level, which static/highlight.js fills with that level's saved words.
    The row exists even when nothing is saved, so the feature is visible rather than hidden."""
    out = []
    multi = len(a["versions"]) > 1
    open_level = a["versions"][default_index(a["versions"])]["level"]
    for v in a["versions"]:
        lv = v["level"].lower()
        at = ' data-qlevel="{}"'.format(lv) if multi else ""
        hide = " hidden" if multi and v["level"] != open_level else ""
        out.append('<details class="qs qs-hl" id="highlights-{lv}"{at}{hide} open>'
                   '<summary><span class="qs-label">Highlights</span>'
                   '<span class="qs-count" data-hl-count>0 saved</span>{chev}</summary>'
                   '<div class="hl-slot" data-hl-slot="{lv}"></div></details>'.format(
                       lv=lv, at=at, hide=hide, chev=CHEVRON_ICON))
    return "".join(out)


def study_html(a):
    """Everything the learner does with this story, in one joined accordion under one heading."""
    rows = (highlights_rows(a) if WORDS_ON else "") + questions_html(a, "after") + activity_html(a) + exercises_html(a)
    if not rows:
        return ""
    return ('<section class="study-tools" aria-labelledby="study-title">'
            '<h2 class="sec-h sec-h-sm" id="study-title">Study this story</h2>'
            '<p class="study-lead">Save the words you want to keep, talk about the story, '
            'then practise the language.</p>'
            '<div class="qs-group">{}</div></section>').format(rows)


def listen_html(a):
    """One quiet player row for each version that has a recording. static/listen.js turns the plain audio
    element into the custom player; without JavaScript the browser's own controls are used."""
    multi = len(a["versions"]) > 1
    d = default_index(a["versions"])
    out = []
    for i, v in enumerate(a["versions"]):
        if not v["audio"]:
            continue
        voice = '<span class="listen-voice">{}</span>'.format(esc(v["voice"])) if v["voice"] else ""
        # a words file next to the recording lets the reader follow the words as they are spoken
        words = v["audio"].rsplit(".", 1)[0] + ".words.json"
        has_words = (STATIC / words.lstrip("/")).is_file()
        out.append(
            '<div class="listen"{id}{hidden} data-title="{title}"{words}><div class="listen-head"><span class="listen-label">Listen</span>{voice}</div>'
            '<audio class="listen-audio" controls preload="metadata" src="{src}"></audio></div>'.format(
                id=' id="l-{}"'.format(v["level"].lower()) if multi else "", hidden=" hidden" if multi and i != d else "",
                title=esc(v["title"]), voice=voice, src=esc(v["audio"]),
                words=' data-words="{}"'.format(esc(asset(words))) if has_words else ""))
    return "\n".join(out)


def listen_script(a):
    f = STATIC / "listen.js"
    if not f.exists() or not any(v["audio"] for v in a["versions"]):
        return ""
    out = '<script src="/listen.js?v={}" defer></script>\n'.format(hashlib.md5(f.read_bytes()).hexdigest()[:8])
    r = STATIC / "readalong.js"
    if r.exists() and any(v["audio"] and (STATIC / (v["audio"].lstrip("/").rsplit(".", 1)[0] + ".words.json")).is_file()
                          for v in a["versions"]):
        out += '<script src="/readalong.js?v={}" defer></script>\n'.format(hashlib.md5(r.read_bytes()).hexdigest()[:8])
    return out


def topics_html(a):
    """Small links to the topic pages, under the article."""
    if not a["tags"]:
        return ""
    return '<nav class="topics" aria-label="Topics"><span class="topics-label">Topics</span>{}</nav>'.format(
        "".join('<a class="chip" href="/tags/{}/">{}</a>'.format(t["slug"], esc(t["label"])) for t in a["tags"]))


def language_html(items):
    """A collapsible tinted box above a level's text, as a task before reading: three short lists (adjectives, phrasal
    verbs, phrases), each item with a short meaning. Closed until opened; the PDF prints it open. Copy list copies the items, and
    Hide meanings blurs the definitions so readers can test themselves, tapping an item to reveal it."""
    if not items:
        return ""
    cols = []
    for key, label in LANG_GROUPS:
        got = [it for it in items if it["group"] == key]
        if not got:
            continue
        lis = "".join(
            '<li class="kl-row" tabindex="0" data-line="{}"><b class="kl-t">{}</b><span class="kl-m">{}</span></li>'.format(
                esc("{} ({}): {}".format(it["term"], it["kind"], it["meaning"])), esc(it["term"]), inline(it["meaning"]))
            for it in got)
        cols.append('<div class="kl-col"><h3 class="kl-h">{}</h3><ul class="kl-list">{}</ul></div>'.format(label, lis))
    n = len(items)
    return ('<details class="kl-box"><summary><span class="kl-title">Useful language</span><span class="kl-count">{n} item{s}</span>{chev}</summary>'
            '<div class="kl-body"><div class="kl-head"><span class="kl-note"></span><span class="kl-btns"><button type="button" class="kl-toggle">Hide meanings</button>'
            '<button type="button" class="kl-copy">Copy list</button></span></div>'
            '<div class="kl-cols">{cols}</div></div></details>').format(n=n, s="" if n == 1 else "s", chev=CHEVRON_ICON, cols="".join(cols))


def versions_html(a):
    v = a["versions"]
    any_lang = any(x["language"] for x in v)
    if len(v) == 1:
        return '{}<div class="prose">\n{}\n</div>{}'.format(language_html(v[0]["language"]), v[0]["html"],
                                                            "\n<script>" + LANG_JS + "</script>" if any_lang else "")
    d = default_index(v)
    panels = "".join(
        '<section class="panel" role="tabpanel" id="v-{k}" aria-labelledby="tab-{k}"{hidden}>'
        '<h2 class="lvl-head">{label} version</h2>{lang}'
        '<div class="prose">\n{html}\n</div></section>'
        .format(k=x["level"].lower(), hidden="" if i == d else " hidden", label=esc(x["level"]), html=x["html"], lang=language_html(x["language"]))
        for i, x in enumerate(v))
    return '<div class="panels">{}</div>\n<script>{}</script>'.format(panels, TABS_JS + (LANG_JS if any_lang else ""))


FIRSTRUN = ('<aside class="guide" id="firstrun" hidden aria-labelledby="firstrun-h">'
            '<h2 id="firstrun-h">New here? This is how it works.</h2>'
            '<ul>'
            '<li>Pick <b>Core</b>, <b>Intermediate</b> or <b>Advanced</b> above. Same story, different English.</li>'
            '<li>Select any words you want to keep, then press Highlight.</li>'
            '<li>Your highlights stay on the page when you come back.</li>'
            '<li>Scroll to the bottom for exercises and questions to talk about.</li>'
            '</ul>'
            '<button type="button" class="guide-x">Got it</button></aside>')

FIRSTRUN_JS = ("(function(){function go(){var g=document.getElementById('firstrun');if(!g)return;"
               "var K='jpn_guide_seen';try{if(localStorage.getItem(K)==='1')return;}catch(e){}"
               "g.hidden=false;"
               "g.querySelector('.guide-x').addEventListener('click',function(){g.hidden=true;"
               "try{localStorage.setItem(K,'1');}catch(e){}});}"
               "if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',go);else go();})();")


# Topics that sit close together, so a games story leads on to a film story before an unrelated one.
TAG_FAMILIES = [{"games", "film", "tv", "fandom", "music", "creativity", "art"},
                {"health", "fitness", "psychology"},
                {"work", "business", "money"},
                {"travel", "geography", "environment"}]


def related(a, pool, want=3):
    """Stories to read next. A companion piece named in the header (`related: slug`, in either direction) comes
    first; then stories that share the narrowest topics (a topic on 5 stories counts far more than one on 56, so
    a shared "Society" no longer outranks a shared "Games"); the nearest in time breaks ties and fills a short row."""
    freq = {}
    for x in pool:
        for t in x["tags"]:
            freq[t["slug"]] = freq.get(t["slug"], 0) + 1
    mine = {t["slug"] for t in a["tags"]}
    named = set(a.get("related") or [])

    def score(x):
        theirs = {t["slug"] for t in x["tags"]}
        s = sum(1.0 / freq[t] for t in mine & theirs)
        s += sum(0.4 for fam in TAG_FAMILIES if mine & fam and theirs & fam)      # same family of topics
        if x["slug"] in named or a["slug"] in (x.get("related") or []):
            s += 100
        return s
    cands = sorted((x for x in pool if x is not a and x["teens"] == a["teens"]), key=lambda x: x["date"], reverse=True)
    return sorted(cands, key=score, reverse=True)[:want]


def next_card(a):
    """A compact version of the archive card, for the end of an article."""
    img = ('<img src="{}"{} sizes="220px" alt="" width="1000" height="666" loading="lazy" decoding="async">'.format(
        esc(asset(a.get("thumb") or a["image"])), srcset(a.get("thumb") or a["image"], 1000))) if a["image"] else ""
    topic = (a["category"] if a["teens"] else (a["tags"][0]["label"] if a["tags"] else ""))
    return ('<li class="nx"><a class="nx-img" href="{url}" tabindex="-1" aria-hidden="true">{img}</a>'
            '<div class="nx-text"><p class="nx-kicker">{topic}</p>'
            '<h3 class="nx-h"><a href="{url}">{title}</a></h3>'
            '<p class="nx-sub">{summary}</p></div></li>').format(
                url=url_of(a), img=img, topic=esc(topic), title=esc(a["title"]), summary=esc(a["summary"]))


# --------------------------------------------------------------- lesson layout
# An article whose header says "layout: lesson" is laid out as a nine-task lesson: warm up and key
# words before the text, then understanding, vocabulary, grammar and a language focus, then speaking.
# The tasks come from content/exercises/<slug>.json. The printed sheet is static/worksheets/, made
# by tools/worksheet.py.

CEFR = {"core": "B1", "intermediate": "B2", "advanced": "C1/C2"}
LS_ACTS = ('<div class="ls-acts"><button type="button" class="ls-btn" data-ls-check>Check answers</button>'
           '<button type="button" class="ls-btn ls-ghost" data-ls-reset>Try again</button>'
           '<button type="button" class="ls-btn ls-ghost" data-ls-show hidden>Show answers</button>'
           '<span class="ls-score" role="status"></span></div>')


def load_lesson(slug):
    f = CONTENT / "exercises" / (slug + ".json")
    if not f.exists():
        return None
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except Exception as err:
        raise SystemExit("{}: {}".format(f.name, err))


def is_lesson(a):
    d = a.get("lesson") or {}
    return a.get("layout") == "lesson" and all(
        (d.get("levels") or {}).get(v["level"].lower(), {}).get("focus") for v in a["versions"])


def lesson_words(d, seed):
    """Eight key words to match before reading, and the fixed order their meanings are listed in.
    A word that is the answer to a later task is left out, so the first task never gives one away."""
    taken = ({x.lower() for i in d["grammar"]["items"] for x in i["a"].split("|")}
             | {i["a"].lower() for i in d["gap"]["items"]})
    words = [w for w in d.get("pre", []) + d["match"] if w["t"].lower() not in taken][:8]
    order = sorted(range(len(words)), key=lambda i: hashlib.md5("{}|{}".format(seed, i).encode("utf-8")).hexdigest())
    return words, order


def ls_task(n, title, hint, how, inner, opened=False):
    return ('<details class="ls-task" data-ls-task="{n}"{o}><summary><span class="ls-num">{n}</span>'
            '<span class="ls-t">{t}</span>{h}<span class="ls-sp"></span>{chev}</summary>'
            '<div class="ls-body">{how}{inner}</div></details>').format(
                n=n, o=" open" if opened else "", t=esc(title),
                h='<span class="ls-hint">{}</span>'.format(esc(hint)) if hint else "",
                chev=CHEVRON_ICON, how='<p class="ls-how">{}</p>'.format(how) if how else "", inner=inner)


def ls_label(n, before, after, what="Answer"):
    """What a screen reader says for one gap: 'Question 3: Residents suffered during the, blank, drought'.
    A few words either side are enough to tell the questions apart without reading the whole sentence."""
    b = " ".join(before.split()[-5:])
    f = " ".join(after.split()[:3])
    return "{} {}: {}{} blank{}".format(what, n, (b + ",") if b else "", "", (", " + f) if f else "").replace(":  ", ": ")


def ls_select(options, answer, start, label="Choose a word"):
    opts = "".join("<option>{}</option>".format(esc(o[:1].upper() + o[1:] if start else o)) for o in options)
    return ('<select class="ls-g" data-a="{a}" aria-label="{l}"><option value=""></option>{o}</select>'
            ).format(a=esc(answer), l=esc(label), o=opts)


def ls_gap_rows(items, bank):
    rows = []
    for n, it in enumerate(items, 1):
        before, after = it["s"].split("____", 1)
        start = before == "" or re.search(r"[.?!]\s$", before) is not None
        rows.append("<li>{}{}{}</li>".format(esc(before), ls_select(bank, it["a"], start, ls_label(n, before, after, "Question")), esc(after)))
    return ('<p class="ls-bank">{}</p><ol class="ls-rows">{}</ol>'.format(
        "".join("<span>{}</span>".format(esc(w)) for w in bank), "".join(rows)))


def ls_questions(a, level, key):
    per = (a["questions"].get("levels") or {}).get(level, {}).get(key)
    return per or a["questions"].get(key) or []


def ls_wrap(a, fn):
    """One block per reading level. The level tabs show the one that matches (data-qlevel)."""
    d = default_index(a["versions"])
    return "".join('<div class="ls-level" data-qlevel="{k}"{hid}>{body}</div>'.format(
        k=v["level"].lower(), hid="" if i == d else " hidden", body=fn(v["level"], a["lesson"]["levels"][v["level"].lower()]))
        for i, v in enumerate(a["versions"]))


def lesson_before(a):
    def one(level, d):
        key = level.lower()
        words, order = lesson_words(d, a["slug"] + key)
        letters = [chr(65 + n) for n in range(len(words))]
        letter_of = {i: letters[pos] for pos, i in enumerate(order)}
        qs = ls_questions(a, level, "before")
        warm = ls_task(1, "Warm up", "{} questions".format(len(qs)), "Talk about these questions with a partner.",
                       '<ol class="ls-qs">{}</ol>'.format("".join("<li>{}</li>".format(inline(q)) for q in qs)), True) if qs else ""
        left = "".join(
            # a box for one letter, as on the printed sheet: type it, or pick the box and then click a meaning
            '<li><b>{t}</b><input class="ls-kwi" type="text" maxlength="1" data-a="{a}" data-max="{m}" aria-label="Letter of the meaning of {t}" '
            'autocomplete="off" autocapitalize="characters" autocorrect="off" spellcheck="false"></li>'.format(
                t=esc(w["t"]), a=letter_of[i], m=letters[-1])
            for i, w in enumerate(words))
        right = "".join('<li data-l="{0}"><b>{0}</b><span>{1}</span></li>'.format(letters[pos], esc(words[i]["d"])) for pos, i in enumerate(order))
        kw = ls_task(2, "Key words", "{} words".format(len(words)),
                     "These words are in the article. Write the letter of each meaning in its box: type it, or choose a box and then click the meaning.",
                     '<div class="ls-kw"><ol class="ls-kw-w">{}</ol><ul class="ls-kw-m">{}</ul></div>'.format(left, right) + LS_ACTS)
        return warm + kw
    return '<section class="ls-sec"><h2 class="ls-stage">Before you read</h2>{}</section>'.format(ls_wrap(a, one))


def lesson_after(a):
    def tasks(level, d):
        tfn = "".join(
            '<li><div class="ls-st"><span>{s}</span><span class="ls-tfn" data-a="{a}" role="group" aria-label="{l}">{b}</span></div>{w}</li>'.format(
                s=esc(t["s"]), a=esc(t["a"]), l=esc("Statement {}, {}: true, false or not given".format(n, " ".join(t["s"].split()[:9]).rstrip(".,;:"))),
                b="".join('<button type="button" aria-pressed="false" data-v="{}">{}</button>'.format(v, "NG" if v == "N" else v) for v in "TFN"),
                w='<p class="ls-why" hidden>{}</p>'.format(esc(t["why"])) if t.get("why") else "")
            for n, t in enumerate(d["tfn"], 1))
        t4 = ls_task(4, "True, false or not given", "{} statements".format(len(d["tfn"])),
                     "Choose <b>T</b> (true), <b>F</b> (false) or <b>NG</b> (the article does not say).",
                     '<ol class="ls-rows">{}</ol>'.format(tfn) + LS_ACTS)
        g = d["gap"]
        bank = sorted([i["a"] for i in g["items"]] + list(g.get("extra") or []), key=str.lower)
        t5 = ls_task(5, "Vocabulary", "{} gaps".format(len(g["items"])),
                     "Complete the sentences with words from the box. Two words are not needed.",
                     ls_gap_rows(g["items"], bank) + LS_ACTS)
        gr = d["grammar"]
        verb = gr["kind"] == "verb"
        rows = []
        for n, it in enumerate(gr["items"], 1):
            before, after = it["s"].split("____", 1)
            rows.append('<li>{}<input class="ls-g" type="text" autocomplete="off" autocapitalize="off" spellcheck="false" '
                        'data-a="{}" aria-label="{}">{} <span class="ls-cue">({})</span></li>'.format(
                            esc(before), esc(it["a"]), esc(ls_label(n, before, after, "Question") + ", using " + it["cue"].upper()), esc(after), esc(it["cue"].upper())))
        t6 = ls_task(6, "Verb forms" if verb else "Word forms", "{} gaps".format(len(gr["items"])),
                     "Write the correct form of the verb in brackets." if verb else
                     "Use the word in brackets to make a word that fits the gap.",
                     '<ol class="ls-rows">{}</ol>'.format("".join(rows)) + LS_ACTS)
        f = d["focus"]
        fbank = sorted([i["a"].lower() for i in f["items"]] + [x.lower() for x in f.get("extra") or []])
        t7 = ls_task(7, "Language focus", f.get("type", ""),
                     "Complete the sentences with words from the box. Two words are not needed. " + esc(f.get("note", "")),
                     ls_gap_rows(f["items"], fbank) + LS_ACTS)
        return t4 + t5 + t6 + t7

    def talk(level, d):
        qs = ls_questions(a, level, "after")
        return ls_task(8, "Talk about it", "{} questions".format(len(qs)),
                       "Discuss in pairs or small groups. Give reasons for your answers.",
                       '<ol class="ls-qs">{}</ol>'.format("".join("<li>{}</li>".format(inline(q)) for q in qs)), True) if qs else ""

    out = ('<section class="ls-sec"><h2 class="ls-stage">After you read<button type="button" data-ls-all>Open all</button></h2>'
           + ls_wrap(a, tasks) + '</section>')
    speak = '<h2 class="ls-stage">Speak</h2>' + ls_wrap(a, talk)
    sp = a["lesson"].get("speak")
    act = (a["questions"].get("activity") or "").strip()
    if sp and not sp.get("a") and act:
        # A Teens story: its group activity (written so nobody has to share anything personal), with useful phrases
        speak += ls_task(9, sp["title"], "", inline(re.sub(r"\s+", " ", act)),
                         '<div class="ls-phr"><h4>Useful phrases</h4><ul>{}</ul></div>'.format(
                             "".join("<li>{}</li>".format(esc(p)) for p in sp["phrases"])))
    elif sp:
        speak += ls_task(9, sp["title"], "", esc(sp["setup"]),
                       '<div class="ls-cards"><div class="ls-card"><h4>Student A · {ar}</h4><p>{at}</p></div>'
                       '<div class="ls-card"><h4>Student B · {br}</h4><p>{bt}</p></div></div>'
                       '<div class="ls-phr"><h4>Useful phrases</h4><ul>{ph}</ul></div><p class="ls-after">{af}</p>'.format(
                           ar=esc(sp["a"]["role"]), at=esc(sp["a"]["text"]), br=esc(sp["b"]["role"]), bt=esc(sp["b"]["text"]),
                           ph="".join("<li>{}</li>".format(esc(p)) for p in sp["phrases"]), af=esc(sp["after"])))
    return '<div class="ls-tasks">{}<section class="ls-sec">{}</section></div>'.format(out, speak)


def lesson_pdf_links(a):
    """The printed worksheet for each level, if tools/worksheet.py has made one."""
    d = default_index(a["versions"])
    out = []
    for i, v in enumerate(a["versions"]):
        k = v["level"].lower()
        name = "worksheets/{}-{}-{}.pdf".format(a["slug"], k, CEFR.get(k, "").replace("/", "-").lower())
        f = STATIC / name
        if f.exists():
            # The saved file gets a short, readable name: "France Making Less Wine, Intermediate B2.pdf"
            save = "{}, {} {}.pdf".format(a.get("short_title") or a["slug"], v["level"], CEFR.get(k, "").replace("/", "-"))
            out.append('<a class="ls-pdf" data-qlevel="{k}"{hid} href="/{n}?v={h}" download="{s}" aria-label="Worksheet PDF">{icon}<span>PDF</span></a>'.format(
                k=k, hid="" if i == d else " hidden", n=name, h=hashlib.md5(f.read_bytes()).hexdigest()[:6], s=esc(save), icon=ICONS["sheet"]))
    return "".join(out)


def save_btn(a):
    """The bookmark in a story's toolbar; static/save.js does the saving."""
    return ('<button type="button" class="ls-save" data-save="{}" aria-pressed="false" title="Save for later">'
            '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" focusable="false"><path d="M6 3.5h12v17l-6-4.6-6 4.6z" '
            'stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/></svg><span>Save</span></button>').format(esc(a["slug"]))


def lesson_script():
    """The lesson page's two scripts: lesson.js checks answers, tour.js is the How it works tour."""
    out = ""
    for name in ("lesson.js", "tour.js"):
        f = STATIC / name
        if f.exists():
            out += '<script src="/{}?v={}" defer></script>\n'.format(name, hashlib.md5(f.read_bytes()).hexdigest()[:8])
    return out


def article_page(a, newer, older, pool=()):
    first = a["versions"][default_index(a["versions"])]
    img = ""
    if a["image"]:
        parts = []
        for text, url in ((a["image_credit"], a["image_credit_url"]), (a["image_licence"], a["image_licence_url"])):
            if text:
                parts.append('<a href="{}" target="_blank" rel="noopener noreferrer">{}</a>'.format(esc(url), esc(text)) if url else esc(text))
        if a["image_credit_note"]:
            parts.append(esc(a["image_credit_note"]))
        label = esc(a["image_credit_label"] or "Photograph")
        credit = '<figcaption class="credit">{}</figcaption>'.format(label + (": " + ", ".join(parts) if parts else "")) if (parts or a["image_credit_label"]) else ""
        img = ('<figure class="hero"><img class="hero-img" src="{}"{} sizes="(max-width: 900px) 92vw, 680px" '
               'alt="{}" width="1400" height="933" fetchpriority="high" decoding="async">{}</figure>').format(
            esc(asset(a["image"])), srcset(a["image"], 1400), esc(a["image_alt"]), credit)
    source = ""
    if a["sources"]:
        def one(s):
            name = '<a href="{}">{}</a>'.format(esc(s["url"]), esc(s["name"])) if s["url"] else esc(s["name"])
            return name + (", " + esc(s["date"]) if s["date"] else "")
        source = '<p class="source">{}: {}</p>'.format("Sources" if len(a["sources"]) > 1 else "Source", "; ".join(one(s) for s in a["sources"]))
    # the AI note still sits on every article, but behind one quiet line instead of under the source;
    # print keeps the plain sentence, since a closed details prints as nothing
    read_aloud = (" The recording is read by a synthetic voice, not by a person."
                  if any(v["audio"] for v in a["versions"]) else "")
    source += ('<details class="art-about"><summary>About this article</summary>'
               '<p class="ai-note">Written with AI assistance and edited by John. The illustration is '
               'generated for this site; it is not a photograph of the events reported.{aloud} '
               'Spotted a mistake? <a href="/contact/">Tell us</a>.</p></details>'
               '<p class="ai-note ai-print">Written with AI assistance and edited by John. '
               'The illustration is AI-generated.{aloud}</p>').format(aloud=read_aloud)
    more = related(a, pool)
    pager = ('<section class="continue-reading" aria-labelledby="continue-title">'
             '<h2 class="sec-h sec-h-sm" id="continue-title">Continue reading</h2>'
             '<ul class="nx-list">{}</ul></section>').format("".join(next_card(x) for x in more)) if more else ""
    main = """<article class="wrap"{locked}>
<header class="article-head">
<div class="art-top artbar metarow{tabcls}">{back}<div class="metaleft"{printlevel}>{tabs}</div>{picker}</div>
{meta}
{firstrun}
<script></script>
<script>{printjs}</script>
<script>{studyjs}</script>
<h1>{title}</h1>
<p class="dek">{summary}</p>
<script>{early}</script>
{img}
{listen}
{before}
</header>
{versions}
<section class="fb" data-feedback aria-labelledby="fb-title" hidden></section>
<footer class="article-info">
{source}
{topics}
</footer>
{study}
{pager}
<p class="print-foot">{foot}</p>
</article>""".format(locked="" if a["slug"] in FREE_SLUGS else ' data-locked="1"', tabs=level_tabs(a), printlevel=(' data-print-level="{}"'.format(esc(first["level"])) if len(a["versions"]) > 1 else ""), tabcls=" has-tabs" if len(a["versions"]) > 1 else "", meta=article_meta(a), picker=tools_html(timer=not a["teens"]), printjs=PRINT_JS, studyjs=STUDY_JS, early=EARLY_LEVEL_JS, firstrun=FIRSTRUN, title=esc(first["title"]), summary=esc(first["summary"]), img=img,
                     back=('<a class="back" href="/teens/"><span class="back-arrow" aria-hidden="true">&larr;</span> <span class="back-word">Teens</span></a>' if a["teens"] else '<a class="back" href="/"><span class="back-arrow" aria-hidden="true">&larr;</span> <span class="back-word">All articles</span></a>'),
                     topics=("" if a["teens"] else topics_html(a)), versions=versions_html(a), listen=listen_html(a), before=questions_html(a, "before"), study=study_html(a), source=source, pager=pager,
                     foot=esc("Read this article online: " + SITE["url"].replace("https://", "") + url_of(a)))
    lesson = is_lesson(a)
    if lesson:
        main = """<article class="wrap ls"{locked}>
<header class="article-head ls-head">
{back}
<script>{studyjs}</script>
<p class="ls-kicker">{kicker}<span>{date}</span>{times}</p>
<h1>{title}</h1>
<p class="dek">{summary}</p>
{img}
<div class="ls-bar">{tabs}<span class="ls-tools">{jump}{pdf}{save}{timer}{tour}</span></div>
<script>{early}</script>
{listen}
{before}
</header>
<div class="ls-paper" id="reading"><section class="ls-sec ls-sec-read">
<h2 class="ls-stage">Read</h2>
<h3 class="ls-readhead"><span class="ls-num">3</span>Read the article</h3>
<p class="ls-how ls-readhow">The paragraphs are numbered. Look out for the key words from task 2.</p>
{versions}
</section></div>
<section class="fb" data-feedback aria-labelledby="fb-title" hidden></section>
{after}
{words}
{support}
<footer class="article-info">
{source}
{topics}
</footer>
{pager}
</article>""".format(locked="" if a["slug"] in FREE_SLUGS else ' data-locked="1"', tabs=level_tabs(a),
                     back=('<a class="back" href="/teens/">' + '<span class="back-arrow" aria-hidden="true">&larr;</span> <span class="back-word">Teens</span></a>' if a["teens"] else '<a class="back" href="/">' + '<span class="back-arrow" aria-hidden="true">&larr;</span> <span class="back-word">All articles</span></a>'),
                     kicker=esc(a["category"] or "Teens") if a["teens"] else esc(a["tags"][0]["label"] if a["tags"] else "News"),
                     # one quiet line after the lesson; not on Teens stories, whose readers are under 18
                     support="" if a["teens"] else ('<p class="ls-support">Was this lesson useful? '
                                                    '<a class="kofi-btn" href="{}" target="_blank" rel="noopener">{}<span>Buy John a coffee</span></a></p>'.format(KOFI, CUP_ICON)),
                     tour=TOUR_BTN, jump=JUMP_LINK,
                     pdf=lesson_pdf_links(a), timer="" if a["teens"] else '<div class="timerpick" id="timerslot"></div>', studyjs=STUDY_JS, early=EARLY_LEVEL_JS,
                     times=read_times(a), save=save_btn(a), date=esc(shown_date(a)), title=esc(first["title"]), summary=esc(first["summary"]),
                     img=re.sub(r"<figcaption.*?</figcaption>", "", img), listen=listen_html(a), before=lesson_before(a),
                     versions=versions_html(a), source=source, topics="" if a["teens"] else topics_html(a), after=lesson_after(a),
                     words=('<section class="study-tools ls-words ls-sec"><h2 class="ls-stage">Your words</h2><div class="qs-group">{}</div></section>'.format(highlights_rows(a)) if WORDS_ON else ""), pager=pager)
    no_js = ".tools{display:none}" + (".vtabs{display:none}.panel[hidden]{display:block!important}.lvl-head{display:block!important}" if len(a["versions"]) > 1 else "")
    return page(url_of(a), main, title=first["title"], desc=first["summary"], image=a["image"] or None, kind="article", article=a,
                current="/teens/" if a["teens"] else None,
                head_extra=HEAD_JS + "<noscript><style>" + no_js + "</style></noscript>\n" + highlight_script() + ("" if a["teens"] else timer_script()) + listen_script(a) + (lesson_script() if lesson else exercises_script(a))
                          + "<script>" + FIRSTRUN_JS + "</script>\n")


def not_found_page(arts=()):
    """A dead end should still offer a way on, so three current stories sit under the message."""
    picks = "".join(next_card(x) for x in list(arts)[:3])
    extra = ('<section class="nextup"><h2 class="sec-h sec-h-sm">Try one of these</h2>'
             '<ul class="nx-list">{}</ul></section>'.format(picks)) if picks else ""
    main = ('<div class="wrap"><h1 class="page-title">Page not found</h1>'
            '<p class="nf-lead">That address does not exist, or the story has moved.</p>'
            '<p><a class="more" href="/">Back to all articles &rarr;</a></p>' + extra + '</div>')
    return page("/404.html", main, title="Page not found")


# ----------------------------------------------------------------------- build

def write(rel, text):
    p = OUT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def last_changed(content_dir, slug, fallback):
    """The day an article's file was last committed, for the sitemap. A file git does not know about uses its publish date."""
    for path in content_dir.glob("*-{}.md".format(slug)):
        try:
            out = subprocess.run(["git", "log", "-1", "--format=%cs", "--", path.name], cwd=str(content_dir),
                                 capture_output=True, text=True, timeout=20).stdout.strip()
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}", out):
                return out
        except (OSError, subprocess.SubprocessError):
            pass
    return str(fallback)


def sitemap_xml(arts, topics, content_dir):
    """Every page a search engine should know about. The My words and Teacher view pages are left out: they are for signed-in readers and are marked noindex."""
    base = SITE["url"].rstrip("/")
    changed = {a["slug"]: last_changed(content_dir, a["slug"], a["date"]) for a in arts}
    newest = max(changed.values()) if changed else None
    rows = [("/", newest)]
    if not ALL_FREE:
        rows += [("/free/", None)]
    for t in topics:
        rows.append(("/tags/{}/".format(t["slug"]), max((changed[a["slug"]] for a in t["arts"]), default=None)))
    teens = [a for a in arts if a["teens"]]
    if teens:
        rows.insert(2, ("/teens/", max(changed[a["slug"]] for a in teens)))
    rows += [("/about/", None), ("/contact/", None), ("/privacy/", None), ("/terms/", None)]
    rows += [(url_of(a), changed[a["slug"]]) for a in arts]
    out = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for path, mod in rows:
        out.append("  <url><loc>{}</loc>{}</url>".format(esc(base + path), "<lastmod>{}</lastmod>".format(mod) if mod else ""))
    out.append("</urlset>")
    return "\n".join(out) + "\n"


def robots_txt():
    return "User-agent: *\nAllow: /\n\nSitemap: {}/sitemap.xml\n".format(SITE["url"].rstrip("/"))


def attach_thumbs(arts, static_dir):
    """Cards use images/thumbs/<same file name> when it exists, so the gallery loads small files."""
    for a in arts:
        a["thumb"] = a["image"]
        if a["image"]:
            t = "images/thumbs/" + Path(a["image"]).name
            if (static_dir / t).exists():
                a["thumb"] = t


def build(content_dir=CONTENT, out_dir=OUT, static_dir=STATIC):
    global OUT
    if out_dir == ROOT / "docs":
        pass
    else:
        tmp = Path(tempfile.gettempdir()).resolve()
        if tmp not in Path(out_dir).resolve().parents:
            sys.exit("Refusing to clear unexpected output folder: {}".format(out_dir))
    arts = load_articles(content_dir)
    for a in arts:
        for v in a["versions"]:
            if v["audio"] and not v["audio"].startswith("http") and not (static_dir / v["audio"].lstrip("/")).is_file():
                sys.exit("The {} version of '{}' points to a recording that does not exist: {}".format(v["level"], a["title"], v["audio"]))
    attach_thumbs(arts, static_dir)
    FREE_SLUGS.clear()
    free = read_settings()["free_articles"]
    if isinstance(free, list):
        known = {a["slug"] for a in arts}
        for slug in free:
            if slug not in known:
                print("Note: site.json lists a free article that does not exist: {}".format(slug))
        free = [a for a in arts if a["slug"] in free] or "all"
    adults = [a for a in arts if not a["teens"]]
    teens = sorted((a for a in arts if a["teens"]), key=lambda a: (a["order"] or 999, a["slug"]))
    FREE_SLUGS.update(a["slug"] for a in (arts if free == "all" else free if isinstance(free, list) else adults[:free]))
    global ALL_FREE
    ALL_FREE = len(FREE_SLUGS) >= len(arts)
    global TEENS_ON
    TEENS_ON = bool(teens)
    OUT = out_dir
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)
    if static_dir.exists():
        for item in static_dir.iterdir():
            dest = out_dir / item.name
            shutil.copytree(item, dest) if item.is_dir() else shutil.copy2(item, dest)
    (out_dir / CSS_NAME).write_text(CSS, encoding="utf-8")

    topics = collect_topics(adults)
    write("index.html", gallery_page(adults, topics, teens=len(teens)))
    if teens:
        write("teens/index.html", teens_page(teens))
    if not ALL_FREE:
        write("free/index.html", gallery_page([a for a in arts if a["slug"] in FREE_SLUGS], topics, FREE_TOPIC))
    for t in topics:
        write("tags/{}/index.html".format(t["slug"]), gallery_page(t["arts"], topics, t))
    write("saved/index.html", saved_page())
    write("about/index.html", about_page())
    write("privacy/index.html", legal_page("/privacy/", "Privacy notice", legal.privacy(SITE), "How johnplusnews handles your information."))
    write("terms/index.html", legal_page("/terms/", "Terms of use", legal.terms(SITE), "The terms for using johnplusnews."))
    write("contact/index.html", legal_page("/contact/", "Contact", legal.contact(SITE), "How to contact johnplusnews and report a mistake."))
    if WORDS_ON:
        write("words/index.html", account_page("/words/", "My words", "words", "The words and phrases you have highlighted in articles, saved to your account."))
    else:   # an old link to My words lands on the account page
        write("words/index.html", account_page("/words/", "Your account", "account", "Your sign-in and your account."))
    write("account/index.html", account_page("/account/", "Your account", "account", "Your sign-in and your account."))
    write("teacher/index.html", account_page("/teacher/", "Teacher view", "teacher", "The words your students have saved, and what they have read."))
    write("articles.json", json.dumps({a["slug"]: dict({"title": a["title"], "topic": a["category"] if a["teens"] else (a["tags"][0]["label"] if a["tags"] else ""),
                                                             "date": "" if a["teens"] else shown_date(a, short=True),
                                                             "img": asset(a.get("thumb") or a["image"]) if a["image"] else ""}, **({"teens": True} if a["teens"] else {})) for a in arts}, ensure_ascii=False))
    write("sitemap.xml", sitemap_xml(arts, topics, content_dir))
    write("robots.txt", robots_txt())
    write("404.html", not_found_page(arts))
    for group, is_teens in ((adults, False), (teens, True)):
        for i, a in enumerate(group):
            if is_teens:   # in the order of the collection: the previous story, then the next
                newer = group[i + 1] if i + 1 < len(group) else None
                older = group[i - 1] if i > 0 else None
            else:
                newer = group[i - 1] if i > 0 else None
                older = group[i + 1] if i + 1 < len(group) else None
            write("articles/{}/index.html".format(a["slug"]), article_page(a, newer, older, group))
    print("Built {} article(s) into {}".format(len(arts), out_dir))


def serve(port=8123):
    import functools
    import http.server
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(OUT))
    print("Preview at http://localhost:{}".format(port))
    http.server.ThreadingHTTPServer(("127.0.0.1", port), handler).serve_forever()


def option(name):
    return Path(sys.argv[sys.argv.index(name) + 1]).resolve() if name in sys.argv else None


if __name__ == "__main__":
    build(option("--content") or CONTENT, option("--out") or OUT, option("--static") or STATIC)
    if "--serve" in sys.argv:
        serve()
