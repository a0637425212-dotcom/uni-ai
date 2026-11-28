"""Deterministic validation of an optimized prompt against the user's original (no model call).

It checks what can be checked without a model:
  - named entities: places, people, companies, brands, products and technical names;
  - numbers, currencies, percentages, ratios and measurements;
  - added numbers, in three tiers (see "value tiers"): a changed user value is hard, a recommended setting for
    a dimension the user left open is allowed and reported, an unsupported claim is hard;
  - explicit constraints ("without new libraries", "sans microservices", "دون تغيير المكتبات");
  - that the result is the instruction itself: no request for a prompt, no compiler notes, no needless headings;
  - language consistency, including Moroccan Darija in Arabic and Latin script and mixed French/Darija;
  - a minimum of shared content with the original (a rewrite that keeps nothing has lost the intent).

Entity detection has three parts. Capitalized or mixed-case Latin tokens are read as names.
Latin words inside Arabic-script text are kept too, since they are usually product or tech names.
A small gazetteer (Moroccan places, common brands and platforms, technical terms, a few local
products) adds names in any script and matches their spellings across scripts, so "Fes", "Fès",
"Fez" and "فاس" count as the same city. It is a gazetteer, not a trained NER model: unknown
lower-case names in Arabic script can still be missed.

Each issue is "hard" (the result is wrong: triggers a repair call, then "failed" if it stays) or "soft"
(worth showing, not worth a repair).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

from app.engine.formats import format_policy, is_prose
from app.engine.intent import _DARIJA_AR, _DARIJA_LATIN, _ENGLISH, _FRENCH, Analysis

_ARABIC_CHAR = re.compile(r"[؀-ۿ]")
_TOKEN = re.compile(r"[\w'’-]+", re.UNICODE)
_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_DIACRITICS = re.compile(r"[ً-ْٰـ]")  # harakat, superscript alef, tatweel
# French words common in Moroccan code-switching that carry no accent or stopword.
_FR_CODESWITCH = {
    "salut", "bonjour", "bonsoir", "merci", "demain", "matin", "soir", "aujourd'hui", "rendez-vous", "reunion",
    "travail", "boulot", "projet", "stage", "voiture", "facture", "devis", "commande", "livraison", "prix",
}  # fmt: skip
_FR_SUFFIX = re.compile(r"(?:tion|ment|eur|euse|ique|elle|onnel|onnelle|aire|eaux?)s?$")

# Alias groups: any member present in the result keeps the entity. Lower-case, accents kept as typed.
_GAZETTEER: list[tuple[str, ...]] = [
    ("casablanca", "casa", "الدار البيضاء", "الدارالبيضاء", "كازا", "كازابلانكا", "dar el beida"),
    ("rabat", "الرباط", "رباط"),
    ("marrakech", "marrakesh", "مراكش"),
    ("fes", "fès", "fez", "فاس"),
    ("tanger", "tangier", "tanja", "طنجة"),
    ("agadir", "أكادير", "اكادير"),
    ("meknes", "meknès", "مكناس"),
    ("oujda", "وجدة"),
    ("tetouan", "tétouan", "تطوان"),
    ("chefchaouen", "chaouen", "شفشاون", "الشاون"),
    ("essaouira", "الصويرة"),
    ("kenitra", "kénitra", "القنيطرة"),
    ("el jadida", "الجديدة"),
    ("ouarzazate", "ورزازات"),
    ("dakhla", "الداخلة"),
    ("laayoune", "laâyoune", "العيون"),
    ("ifrane", "إفران", "افران"),
    ("nador", "الناظور", "ناظور"),
    ("sale", "salé", "سلا"),
    ("mohammedia", "المحمدية"),
    ("beni mellal", "بني ملال"),
    ("safi", "آسفي", "اسفي"),
    ("taza", "تازة"),
    ("larache", "العرائش"),
    ("al hoceima", "الحسيمة"),
    ("errachidia", "الرشيدية"),
    ("tiznit", "تيزنيت"),
    ("morocco", "maroc", "المغرب", "lmghrib", "maghrib"),
    ("hassan ii", "الحسن الثاني"),
    ("facebook", "فيسبوك", "فايسبوك"),
    ("instagram", "انستغرام", "إنستغرام", "انستجرام", "insta"),
    ("tiktok", "تيك توك", "تيكتوك"),
    ("whatsapp", "واتساب", "واتساپ"),
    ("youtube", "يوتيوب"),
    ("linkedin", "لينكدإن", "لينكد إن"),
    ("google", "غوغل", "جوجل"),
    ("chatgpt", "تشات جي بي تي"),
    ("react", "رياكت"),
    ("python", "بايثون"),
    ("javascript", "جافاسكريبت"),
    ("typescript",),
    ("node.js", "nodejs", "node"),
    ("django",),
    ("fastapi",),
    ("postgresql", "postgres"),
    ("docker",),
    ("console", "الكونسول", "كونسول"),
    ("api", "واجهة برمجة"),
    ("login", "تسجيل الدخول", "connexion"),
    ("atay", "أتاي", "اتاي", "الأتاي", "الاتاي", "thé à la menthe", "mint tea"),
    ("argan", "argane", "أركان", "اركان", "الأركان", "أرگان"),
    ("amlou", "أملو", "املو"),
    ("riad", "riads", "رياض"),
    ("dirham", "dirhams", "mad", "dh", "dhs", "درهم", "دراهم"),
]
_ALIAS_TO_GROUP = {alias: i for i, group in enumerate(_GAZETTEER) for alias in group}

_CURRENCIES: dict[str, tuple[str, ...]] = {
    "MAD": ("mad", "dh", "dhs", "dirham", "dirhams", "درهم", "دراهم", "درهماً", "درهما"),
    "EUR": ("€", "eur", "euro", "euros", "يورو"),
    "USD": ("$", "usd", "dollar", "dollars", "دولار"),
}
_UNITS: dict[str, tuple[str, ...]] = {
    "percent": ("%", "٪", "percent", "pourcent", "pour cent", "في المئة", "بالمئة"),
    "words": ("word", "words", "mot", "mots", "كلمة", "كلمات", "kalma", "klmat"),
    "characters": ("character", "characters", "caractère", "caractères", "حرف", "أحرف"),
    "km": ("km", "kilomètre", "kilometers", "كلم"),
    "kg": ("kg", "kilo", "kilos", "كلغ"),
    "minutes": ("minute", "minutes", "min", "دقيقة", "دقائق"),
    "seconds": ("second", "seconds", "seconde", "secondes", "ثانية", "ثوان"),
}
_RATIO = re.compile(r"\b\d{1,2}\s*[:/x×]\s*\d{1,2}\b")
# Digits glued to letters are Latin-script Darija sounds ("3afak", "n2ajjel") or model names ("X2"), not numbers.
_NUMBER = re.compile(r"(?<![^\W\d_])\d+(?:[.,]\d+)?(?![^\W\d_])")
_THOUSANDS = re.compile(r"(?<=\d)[ ,.  ](?=\d{3}(?!\d))")
# A number the model adds next to one of these is a format suggestion ("120 words"), not a fact.
_FORMAT_UNIT = re.compile(
    r"^\s*(?:-|à|to|a|و|إلى)?\s*(?:\d+\s*)?(?:words?|mots?|كلمة|كلمات|slides?|diapositives?|points?|bullets?|"
    r"sentences?|phrases?|lines?|lignes?|paragraphs?|paragraphes?|characters?|caractères?|options?|ideas?|idées?|"
    r"sections?|steps?|étapes?|نقاط|نقطة|جمل|أسطر|فقرات|خطوات)(?!\w)",
    re.I,
)
_NEGATION = re.compile(
    r"(?:without|no|not|don't|do not|avoid|never|sans|pas de|éviter|jamais|بدون|دون|بلا|لا|ما\s+\S+ش|bla|bla ma)"
    r"\s+(.{2,60}?)(?:[.,;!?]|$)",
    re.I,
)
_SENTENCE_START = re.compile(r"(?:^|[.!?:\n]\s*)([A-ZÀ-Ý][\w'’-]*)")
_COMMON_CAPS = {"i", "a", "an", "the", "my", "please", "write", "create", "make", "help", "fix", "salut", "hello", "hi"}
_MONTHS = {
    "january",
    "february",
    "march",
    "april",
    "may",
    "june",
    "july",
    "august",
    "september",
    "october",
    "november",
    "december",
    "janvier",
    "février",
    "mars",
    "avril",
    "mai",
    "juin",
    "juillet",
    "août",
    "septembre",
    "octobre",
    "novembre",
    "décembre",
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
}
_STOP = (
    _ENGLISH
    | _FRENCH
    | {
        "that",
        "this",
        "your",
        "from",
        "into",
        "about",
        "avec",
        "dans",
        "sur",
        "pour",
        "par",
        "que",
        "qui",
        "une",
        "des",
        "les",
        "في",
        "من",
        "على",
        "إلى",
        "الى",
        "مع",
        "عن",
        "هذا",
        "هذه",
        "التي",
        "الذي",
    }
)


@dataclass
class Issue:
    code: str  # hard: entity_missing | number_missing | constraint_changed | claim_invented | currency_missing |
    #            unit_missing | constraint_missing | wrong_language | intent_downgraded | unneeded_questions |
    #            contradictory_instructions | prompt_about_prompt
    #      soft: value_suggested | number_added_format | number_unverified | meta_leakage | section_overuse |
    #            intent_drift
    severity: str  # hard | soft
    detail: str  # the value involved, e.g. "Fes" or "500"
    message: str  # for the user
    instruction: str  # for a repair call


@dataclass
class LanguageProfile:
    primary: str  # en | fr | ar | ary
    script: str  # latin | arabic | mixed
    mixed_fr_darija: bool = False
    scores: dict[str, int] = field(default_factory=dict)


@dataclass
class Validation:
    issues: list[Issue]
    entities: list[str]
    language: LanguageProfile
    output_language: LanguageProfile

    @property
    def hard(self) -> list[Issue]:
        return [i for i in self.issues if i.severity == "hard"]

    @property
    def passed(self) -> bool:
        return not self.hard


# ── normalization ─────────────────────────────────────────────────────────────


def normalize(text: str) -> str:
    """Lower-case, Western digits, Arabic letter variants unified, diacritics and tatweel removed."""
    text = unicodedata.normalize("NFKC", text).translate(_DIGITS).lower()
    text = _DIACRITICS.sub("", text)
    text = re.sub("[أإآٱ]", "ا", text).replace("ى", "ي").replace("ة", "ه").replace("ؤ", "و").replace("ئ", "ي")
    return text


def _fold_accents(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn")


def _contains(haystack_norm: str, needle: str) -> bool:
    n = normalize(needle)
    if not n:
        return True
    if _ARABIC_CHAR.search(n):
        # Arabic: allow attached prefixes (ال، لل، ب، ف، و، ل، ك) by plain substring match.
        return n in haystack_norm or n.removeprefix("ال") in haystack_norm
    folded = _fold_accents(haystack_norm)
    return re.search(rf"(?<![\w]){re.escape(_fold_accents(n))}(?![\w])", folded) is not None


# Consonant skeletons, to recognise a Latin name written in Arabic script (Nador ~ الناظور,
# Lalla Saida ~ لالة سعيدة). Vowels, semi-vowels and ع are dropped; close sounds share a letter.
_LATIN_DIGRAPHS = (("ch", "s"), ("sh", "s"), ("kh", "x"), ("gh", "g"), ("th", "t"), ("dh", "d"), ("ou", ""), ("ck", "k"))
_LATIN_MAP = str.maketrans({"c": "k", "q": "k", "z": "z", "v": "f", "p": "b", "j": "j", "x": "x", "7": "h", "9": "k"})
_ARABIC_MAP = {
    "ب": "b", "پ": "b", "ت": "t", "ث": "t", "ط": "t", "ج": "j", "ح": "h", "ه": "h", "خ": "x", "د": "d", "ذ": "d",
    "ض": "d", "ظ": "d", "ر": "r", "ز": "z", "س": "s", "ص": "s", "ش": "s", "غ": "g", "گ": "g", "ف": "f", "ڤ": "f",
    "ق": "k", "ك": "k", "ل": "l", "م": "m", "ن": "n",
}  # fmt: skip


def _collapse(chars: str) -> str:
    return re.sub(r"(.)\1+", r"\1", chars)


def _skeleton_latin(word: str) -> str:
    w = _fold_accents(word.lower())
    w = w[:-1] if len(w) > 3 and w.endswith("h") and w[-2] in "aeiou" else w  # Fatimah ~ فاطمة
    for a, b in _LATIN_DIGRAPHS:
        w = w.replace(a, b)
    w = w.translate(_LATIN_MAP)
    return _collapse(re.sub(r"[^bdfghjklmnrstxz]", "", w))


def _skeleton_arabic(word: str) -> str:
    w = normalize(word)
    w = re.sub(r"^(?:وال|بال|فال|لل|ال)", "", w) if len(w) > 4 else w
    w = w[:-1] if len(w) > 2 and w.endswith("ه") else w  # ة (normalized to ه) is a vowel ending
    return _collapse("".join(_ARABIC_MAP.get(ch, "") for ch in w))


def _transliterated(entity: str, optimized: str) -> bool:
    """A Latin-script name kept in Arabic script: consecutive Arabic words with the same skeletons."""
    parts = [_skeleton_latin(w) for w in _TOKEN.findall(entity)]
    if not parts or not all(parts) or sum(map(len, parts)) < 3:
        return False
    words = [_skeleton_arabic(w) for w in _TOKEN.findall(optimized) if _ARABIC_CHAR.search(w)]
    n = len(parts)
    return any(words[i : i + n] == parts for i in range(len(words) - n + 1))


def _arabic_stem(word: str) -> str:
    """Light stem for matching a constraint across verb forms (نذكر ~ تذكرش ~ يذكر)."""
    w = normalize(word).removesuffix("ش")
    w = re.sub(r"^(?:ال|ما)", "", w)
    return w[1:] if len(w) >= 4 and w[0] in "نتيا" else w


# ── language ──────────────────────────────────────────────────────────────────


def language_profile(text: str) -> LanguageProfile:
    """Language and script of a text, with Darija in Arabic or Latin script and French/Darija mixing."""
    words = [w.lower() for w in _TOKEN.findall(text)]
    arabic = len(_ARABIC_CHAR.findall(text))
    letters = sum(ch.isalpha() for ch in text) or 1
    ratio = arabic / letters
    script = "arabic" if ratio > 0.6 else "mixed" if ratio > 0.15 else "latin"
    darija_ar = sum(w in _DARIJA_AR or w.removeprefix("و") in _DARIJA_AR for w in words)
    # Latin Darija: marker words, plus the digits used for Arabic sounds inside words (3, 7, 9).
    darija_lat = sum(w in _DARIJA_LATIN for w in words) + sum(
        bool(re.search(r"[a-z][379]|[379][a-z]", w)) and not w.isdigit() for w in words
    )
    fr = sum(w in _FRENCH for w in words) + sum(bool(re.search(r"[éèêàçùâîôœ]", w)) for w in words)
    en = sum(w in _ENGLISH for w in words)
    if darija_lat:
        # French inside Latin Darija often has no stopword or accent ("salut", "demain matin", "professionnel").
        fr += sum(w in _FR_CODESWITCH or (len(w) >= 7 and bool(_FR_SUFFIX.search(w)) and w not in _ENGLISH) for w in words)
    scores = {"ary_ar": darija_ar, "ary_lat": darija_lat, "fr": fr, "en": en}
    if script != "latin":
        primary = "ary" if darija_ar or (darija_lat >= 2) else "ar"
        return LanguageProfile(primary, script, False, scores)
    if darija_lat >= 2 and darija_lat >= en:
        return LanguageProfile("ary", script, fr >= 2, scores)
    if fr > en:
        return LanguageProfile("fr", script, darija_lat >= 1, scores)
    return LanguageProfile("en", script, False, scores)


def language_ok(expected: LanguageProfile, actual: LanguageProfile) -> bool:
    """Darija may be answered in Darija or Arabic (either script); mixed French/Darija also in French."""
    if expected.primary == "ary":
        return actual.primary in {"ary", "ar"} or (expected.mixed_fr_darija and actual.primary == "fr")
    if expected.primary == "ar":
        return actual.primary in {"ar", "ary"}
    if expected.primary == "fr" and expected.mixed_fr_darija:
        return actual.primary in {"fr", "ary"}
    return actual.primary == expected.primary


_LANG_NAME = {"en": "English", "fr": "French", "ar": "Arabic", "ary": "Moroccan Darija"}


# ── extraction ────────────────────────────────────────────────────────────────


def entities(text: str) -> list[str]:
    """Names worth keeping, in order of appearance, deduplicated by alias group."""
    found: list[str] = []
    seen_groups: set[int] = set()
    seen: set[str] = set()
    norm = normalize(text)

    def add(name: str) -> None:
        key = normalize(name)
        group = _ALIAS_TO_GROUP.get(key)
        if group is not None:
            if group in seen_groups:
                return
            seen_groups.add(group)
        if key in seen or key in _STOP or key in _MONTHS or len(key) < 2:
            return
        if any(re.search(rf"(?<!\w){re.escape(key)}(?!\w)", normalize(f)) for f in found):
            return  # already covered by a longer name ("Nopal" inside "Nopal Maroc")
        if any(re.search(r"(?<!\w)" + re.escape(normalize(f)) + r"(?!\w)", key) for f in found):
            return  # extends a name already kept ("Hassan II Mosque" after "Hassan II")
        seen.add(key)
        found.append(name)

    # Gazetteer, any script (currencies are checked separately).
    for i, group in enumerate(_GAZETTEER):
        if group[0] == "dirham":
            continue
        for alias in group:
            if _contains(norm, alias):
                if i not in seen_groups:
                    seen_groups.add(i)
                    seen.add(normalize(alias))
                    found.append(_original_span(text, alias))
                break

    starts = {m.group(1) for m in _SENTENCE_START.finditer(text)}
    arabic_text = bool(_ARABIC_CHAR.search(text))
    # Capitalized sequences ("Hassan II", "Atlas Coffee"), acronyms and CamelCase in Latin script.
    for m in re.finditer(r"\b([A-ZÀ-Ý][\w'’-]*(?:\s+(?:[A-Z][\w'’-]*|II|III|IV|V|VI))*)", text):
        parts = m.group(1).strip().split()
        while parts and parts[0].lower() in _COMMON_CAPS | _STOP:  # "My React" → "React"
            parts = parts[1:]
        if not parts:
            continue
        phrase = " ".join(parts)
        first = parts[0]
        if first != m.group(1).split()[0]:
            starts.discard(first)
        if first in starts and " " not in phrase and phrase.lower() in _COMMON_CAPS | _STOP:
            continue
        if first in starts and " " not in phrase and not _looks_like_name(phrase):
            continue
        add(phrase)
    # Latin words inside Arabic-script text are product or tech names.
    if arabic_text:
        for m in re.finditer(r"\b[A-Za-z][A-Za-z0-9.+#-]{1,}\b", text):
            add(m.group(0))
    # Quoted strings.
    for m in re.finditer(r"[\"“«]([^\"”»]{2,40})[\"”»]", text):
        add(m.group(1).strip())
    return found


def _looks_like_name(word: str) -> bool:
    """A sentence-initial capitalized word is a name only if it looks like one (CamelCase, acronym)."""
    return bool(re.search(r"[a-z][A-Z]|^[A-Z]{2,}$", word))


def _original_span(text: str, alias: str) -> str:
    m = re.search(re.escape(alias), text, re.I)
    return m.group(0) if m else alias


def numbers(text: str) -> list[str]:
    text = _THOUSANDS.sub("", text.translate(_DIGITS))
    return list(dict.fromkeys(_NUMBER.findall(text)))


# ── value tiers ───────────────────────────────────────────────────────────────
# A number in the result that the user didn't write is one of three things, decided from its context:
#   1. a user fact changed: the user gave a value for the same dimension (10 s) and the result says another (8 s);
#   2. an expert recommendation: a value for a technical dimension the user left open (85mm, 24 fps, 768px,
#      Python 3.12). Allowed, and reported as "UNI suggested";
#   3. an unsupported claim about the world or the user's business (a price, a %, a customer count, "since
#      1987", "rated 4.9"). Hard.
# A number that matches none of these is reported (soft) so the user can check it.

_N = r"(?P<n>\d+(?:[.,]\d+)?)"
_TECH = (
    r"python|powershell|bash|node(?:\.?js)?|react|next\.?js|vue|nuxt|angular|svelte|typescript|javascript|"
    r"ecmascript|java|jdk|php|ruby|rails|golang|rust|swift|kotlin|dart|flutter|django|fastapi|flask|laravel|"
    r"symfony|spring boot|\.net|dotnet|postgres(?:ql)?|mysql|mariadb|sqlite|mongodb|redis|docker|kubernetes|"
    r"tailwind(?:css)?|bootstrap|ios|android|windows|macos|ubuntu|debian|html|css|unity|unreal(?: engine)?|"
    r"blender|excel|wordpress|woocommerce|shopify|gpt|claude|gemini|llama|mistral|veo|kling|seedance|midjourney|"
    r"sora|eleven(?:labs)?|nano banana|wan|minimax|after effects|premiere(?: pro)?|photoshop|illustrator|figma|"
    r"lottie|three\.js|gsap|chrome|firefox|iphone|ipad|galaxy|pixel"
)
# (dimension, pattern). Each pattern has a group "n"; the amount is normalized by _amount().
_DIMENSIONS: list[tuple[str, re.Pattern[str]]] = [
    ("timing", re.compile(_N + r"\s*(?:ms|milliseconds?|millisecondes?)(?![^\W\d_])", re.I)),
    (
        "duration",
        re.compile(
            _N + r"\s*-?\s*(?P<u>s|secs?|seconds?|secondes?|ثوان[يٍ]?|ثانية|mins?|minutes?|دقيقة|دقائق)(?![^\W\d_])",
            re.I,
        ),
    ),
    ("frame_rate", re.compile(_N + r"\s*(?:fps|ips|i/s|images? par seconde|frames? per second)(?![^\W\d_])", re.I)),
    ("resolution", re.compile(r"(?<![\w.])(?P<n>\d{3,4}\s*[x×]\s*\d{3,4}|\d{3,4}\s*p|[1-8]\s*k)(?![^\W\d_])", re.I)),
    ("focal_length", re.compile(_N + r"\s*mm(?![^\W\d_])", re.I)),
    ("pixels", re.compile(_N + r"\s*(?:px|pixels?|بكسل|بيكسل)(?![^\W\d_])", re.I)),
    ("sample_rate", re.compile(_N + r"\s*k?hz(?![^\W\d_])", re.I)),
    ("loudness", re.compile(r"(?P<n>-?\d+(?:[.,]\d+)?)\s*(?:lufs|db)(?![^\W\d_])", re.I)),
    ("tempo", re.compile(_N + r"\s*bpm(?![^\W\d_])", re.I)),
    ("angle", re.compile(_N + r"\s*(?:°|degrees?|degrés?)", re.I)),
    (
        "version",
        re.compile(
            rf"(?:(?<![\w.])(?:{_TECH})\s*v?|(?<![\w-])(?:--v|v|version|ver\.?)\s*)(?P<n>\d+(?:\.\d+)*)(?![\w.]*\d)", re.I
        ),
    ),
    (
        "ratio",
        re.compile(r"(?<![\d:/.])(?P<n>\d{1,2}(?:\.\d{1,2})?\s*[:/∶]\s*\d{1,2})(?![\d:/])"),
    ),
    (
        "count",
        re.compile(
            _N + r"\s*(?:-|à|to|a|و|إلى)?\s*(?:\d+\s*)?(?P<u>words?|mots?|كلمة|كلمات|slides?|diapositives?|points?|"
            r"bullets?|sentences?|phrases?|lines?|lignes?|paragraphs?|paragraphes?|characters?|caractères?|"
            r"options?|ideas?|idées?|sections?|steps?|étapes?|hashtags?|نقاط|نقطة|جمل|أسطر|فقرات|خطوات)(?![^\W\d_])",
            re.I,
        ),
    ),
]
_KNOWN_RATIOS = {
    "1:1", "4:3", "3:4", "3:2", "2:3", "16:9", "9:16", "4:5", "5:4", "21:9", "9:21", "2:1", "1:2", "5:2", "2:5",
    "1:4", "4:1", "1:8", "8:1", "3:1", "1:3", "2.39:1", "2.35:1", "1.85:1",
}  # fmt: skip
_RATIO_CONTEXT = re.compile(
    r"(?:ratio|aspect|format|portrait|landscape|vertical|horizontal|cadrage|--ar|نسبة|عمودي|أفقي)[^.\n]{0,25}$", re.I
)
# Dimensions where a smaller value is a part of the user's value (a 4 s shot inside a 10 s clip), not a change.
_BUDGET = {"duration", "count"}
_DIM_LABEL = {
    "timing": "timing", "duration": "duration", "frame_rate": "frame rate", "resolution": "resolution",
    "focal_length": "focal length", "pixels": "size in pixels", "sample_rate": "sample rate",
    "loudness": "loudness", "tempo": "tempo", "angle": "angle", "version": "version", "ratio": "aspect ratio",
    "count": "length or count",
}  # fmt: skip
# A percentage is a setting next to one of these words ("scale from 92% to 100%"), otherwise a claim.
_PERCENT_SETTING = re.compile(
    r"(?:scale|opacity|zoom|size|width|height|speed|volume|crop|margin|padding|blur|stability|similarity|"
    r"saturation|contrast|brightness|exposure|strength|weight|échelle|opacité|taille|largeur|hauteur|vitesse|"
    r"flou|luminosité|contraste|exposition|intensité|حجم|عرض|ارتفاع|شفافية)[^.\n]{0,30}$",
    re.I,
)
_CLAIM_NOUNS = (
    r"customers?|clients?|users?|utilisateurs?|members?|membres?|followers?|abonnés?|subscribers?|downloads?|"
    r"téléchargements?|reviews?|avis|students?|élèves?|étudiants?|patients?|employees?|employés?|salariés?|staff|"
    r"guests?|invités?|participants?|attendees?|orders?|commandes?|sales|ventes|stores?|shops?|"
    r"magasins?|boutiques?|branches?|agences?|countries|pays|cities|villes|projects?|projets?|partners?|partenaires?|"
    r"awards?|récompenses?|trophées?|distinctions?|جوائز|جائزة|"
    r"زبون|زبناء|زبائن|عميل|عملاء|مستخدم|مستخدمين|متابع|متابعين|موظف|موظفين|طلب|طلبات"
)
_PERCENT_CUE = re.compile(_N + r"\s*(?:%|٪|percent|pour ?cent|في المئة|بالمئة)", re.I)
_CLAIM_CUES: list[re.Pattern[str]] = [
    # currency next to the number
    re.compile(_N + r"\s*(?:mad|dhs?|dirhams?|€|eur|euros?|usd|\$|dollars?|درهم|دراهم|ريال)(?![^\W\d_])", re.I),
    re.compile(r"(?:€|\$|(?<![^\W\d_])(?:mad|usd|eur))\s*" + _N, re.I),
    # a percentage that is not a setting
    _PERCENT_CUE,
    # counts of people, customers, orders...
    re.compile(_N + r"\s*\+?\s*(?:\w+\s+)?(?:" + _CLAIM_NOUNS + r")(?![^\W\d_])", re.I),
    # founding year, years of experience
    re.compile(
        r"(?:since|depuis|founded in|established in|est\.|fondée? en|créée? en|منذ|تأسست?\s*(?:سنة|عام)?)\s*"
        r"(?:\w+\s+)?(?P<n>(?:19|20)\d{2})(?!\d)",
        re.I,
    ),
    re.compile(
        _N + r"\s*\+?\s*(?:years?|ans|سنة|سنوات)\s+(?:of\s+)?(?:experience|d'expérience|d’expérience|expérience|"
        r"in business|خبرة)",
        re.I,
    ),
    # ratings and multipliers
    re.compile(_N + r"\s*(?:stars?|étoiles?|نجوم|/\s*5\b|/\s*10\b)", re.I),
    re.compile(r"(?:rated|rating|noté|notée|note de|تقييم)\s*(?:of\s+)?" + _N, re.I),
    re.compile(_N + r"\s*(?:x|×|times|fois)\s+(?:more|faster|better|less|plus|moins|mieux)", re.I),
    # a date: a day next to a month name
    re.compile(r"(?P<n>\d{1,2})(?:st|nd|rd|th|er)?\s+(?:" + "|".join(sorted(_MONTHS, key=len, reverse=True)) + r")\b", re.I),
    re.compile(r"\b(?:" + "|".join(sorted(_MONTHS, key=len, reverse=True)) + r")\s+(?P<n>\d{1,2})(?!\d)", re.I),
]
# Claims without a number. Kept only when the user didn't say them and the result asserts them.
_CLAIM_PHRASES = re.compile(
    r"award[- ]winning|prize[- ]winning|primée?s?\b|#\s?1\b|\bn[°o]\s?1\b|\bno\.\s?1\b|\bnumber one\b|\bnuméro un\b|"
    r"best[- ]?sell(?:ing|ers?)\b|\bclinically proven\b|cliniquement prouvée?s?|scientifically proven|"
    r"scientifiquement prouvée?s?|\bstudies (?:show|prove)\b|\bles études (?:montrent|prouvent)\b|"
    r"according to (?:a |recent |the latest )?(?:study|studies|research|survey)|\bselon (?:une|des|les) études?\b|"
    r"certified organic|certifiée? bio|100\s?% natur(?:al|el|elle)\b|\bthe best in (?:town|the city|morocco)\b|"
    r"\ble meilleur (?:de la ville|du maroc)\b|\bmarket leader\b|\bleader du marché\b",
    re.I,
)
_NEG_WORDS = re.compile(
    r"\b(?:no|not|never|without|avoid|don't|do not|aucune?|pas|sans|jamais|ni|éviter?|évitez|n'|ne)\b"
    r"|(?<!\w)(?:لا|بدون|دون|بلا|ما)(?!\w)",
    re.I,
)
_QUOTED = re.compile(r"[«“\"‘']([^»”\"’']{1,80})[»”\"’']")


@dataclass(frozen=True)
class _Value:
    dim: str
    amount: str
    text: str
    start: int
    end: int


def _prep(text: str) -> str:
    return _THOUSANDS.sub("", unicodedata.normalize("NFKC", text).translate(_DIGITS))


def _amount(dim: str, m: re.Match[str]) -> str:
    raw = re.sub(r"\s", "", m.group("n")).replace(",", ".").replace("∶", ":").lower()
    if dim == "duration":
        unit = m.group("u").lower()
        seconds = float(raw) * (60 if unit.startswith(("min", "دقي", "دقا")) else 1)
        return f"{seconds:g}"
    if dim == "count":
        return f"{float(raw):g}:{_fold_accents(m.group('u').lower()).rstrip('s')[:5]}"
    if dim == "ratio":
        return raw.replace("/", ":")
    if dim == "resolution":
        return raw.replace("×", "x")
    if dim == "version":
        return raw
    try:
        return f"{float(raw):g}"
    except ValueError:
        return raw


def _values(text: str) -> list[_Value]:
    """Values tied to a technical dimension, in a text already passed through _prep()."""
    out: list[_Value] = []
    taken: list[tuple[int, int]] = []
    for dim, pat in _DIMENSIONS:
        for m in pat.finditer(text):
            if any(s < m.end() and m.start() < e for s, e in taken):
                continue
            if dim == "ratio":
                r = _amount(dim, m)
                if not (r in _KNOWN_RATIOS and ":" in m.group("n")) and not _RATIO_CONTEXT.search(text[: m.start()]):
                    continue
            out.append(_Value(dim, _amount(dim, m), m.group(0).strip(), m.start(), m.end()))
            taken.append((m.start(), m.end()))
    return out


def _show(dim: str, amount: str) -> str:
    """A normalized amount, written back for a message."""
    if dim == "duration":
        return f"{amount} s"
    if dim == "count":
        return amount.split(":")[0]
    return amount


def _sentence(text: str, start: int, end: int) -> str:
    a = max(text.rfind(c, 0, start) for c in ".!?\n")
    b = min([i for i in (text.find(c, end) for c in ".!?\n") if i >= 0] or [len(text)])
    return text[a + 1 : b]


def _mentioned_not_asserted(text: str, start: int, end: int) -> bool:
    """Inside a negated sentence ("no invented figures such as #1") or in quotes."""
    if _NEG_WORDS.search(_sentence(text, start, end)):
        return True
    return any(q.start() <= start and end <= q.end() for q in _QUOTED.finditer(text))


@dataclass
class _Tiers:
    claims: list[str] = field(default_factory=list)  # hard
    changed: list[tuple[str, list[str], str]] = field(default_factory=list)  # hard: (dimension, user's, result's)
    suggested: list[str] = field(default_factory=list)  # soft: values for dimensions the user left open
    formats: list[str] = field(default_factory=list)  # soft: lengths and counts the user didn't set
    unverified: list[str] = field(default_factory=list)  # soft: numbers with no context
    kept_by_value: set[str] = field(default_factory=set)  # user numbers kept in another form (1 min = 60 s)
    changed_numbers: set[str] = field(default_factory=set)  # user numbers replaced by another value
    kept_dims: set[str] = field(default_factory=set)  # dimensions whose user value the result kept


def value_tiers(original: str, optimized: str) -> _Tiers:
    src_text, text = _prep(original), _prep(optimized)
    src = set(numbers(original))
    tiers = _Tiers()
    user: dict[str, set[str]] = {}
    user_nums: dict[str, dict[str, list[str]]] = {}  # dimension -> amount -> the user's numbers as written
    for v in _values(src_text):
        user.setdefault(v.dim, set()).add(v.amount)
        user_nums.setdefault(v.dim, {})[v.amount] = numbers(v.text)
    out = _values(text)
    out_by_dim: dict[str, set[str]] = {}
    for v in out:
        out_by_dim.setdefault(v.dim, set()).add(v.amount)
    covered: list[tuple[int, int]] = []

    def num(a: str) -> float | None:
        try:
            return float(a.split(":")[0])
        except ValueError:
            return None

    for v in out:
        covered.append((v.start, v.end))
        given = user.get(v.dim)
        if v.amount in (given or ()):
            tiers.kept_by_value.update(user_nums[v.dim][v.amount])
            tiers.kept_dims.add(v.dim)
            continue
        if given:
            same_family = {g for g in given if v.dim != "count" or g.split(":")[1] == v.amount.split(":")[1]}
            if not same_family:
                tiers.formats.append(v.text)
                continue
            kept = bool(same_family & out_by_dim.get(v.dim, set()))
            bigger = (
                v.dim in _BUDGET
                and (x := num(v.amount)) is not None
                and all((g_n := num(g)) is not None and x > g_n for g in same_family)
            )
            if not kept or bigger:
                tiers.changed.append((v.dim, sorted(same_family), v.text))
                tiers.changed_numbers.update(n for g in same_family for n in user_nums[v.dim][g])
            continue
        if all(n in src for n in numbers(v.text)) and numbers(v.text):
            continue  # the user wrote these numbers, just without the unit
        (tiers.formats if v.dim == "count" else tiers.suggested).append(v.text)

    for pat in _CLAIM_CUES:
        for m in pat.finditer(text):
            n = re.sub(r"\s", "", m.group("n"))
            if any(s <= m.start("n") < e for s, e in covered):
                continue
            if pat is _PERCENT_CUE and _PERCENT_SETTING.search(text[: m.start()]):
                tiers.suggested.append(m.group(0).strip())
                covered.append((m.start("n"), m.end("n")))
                continue
            covered.append((m.start("n"), m.end("n")))
            if n in src or n.replace(".", ",") in src:
                continue
            if _mentioned_not_asserted(text, m.start(), m.end()):
                tiers.unverified.append(n)
            else:
                tiers.claims.append(m.group(0).strip())
    src_norm = normalize(original)
    for m in _CLAIM_PHRASES.finditer(text):
        if _contains(src_norm, m.group(0)) or _mentioned_not_asserted(text, m.start(), m.end()):
            continue
        tiers.claims.append(m.group(0).strip())

    user_ratios = {re.sub(r"\s", "", r) for r in _RATIO.findall(original)}
    for m in _NUMBER.finditer(text):
        n = m.group(0)
        if any(s <= m.start() < e for s, e in covered):
            continue
        if n in src or (n.isdigit() and int(n) <= 10) or any(n in r for r in user_ratios):
            continue
        tiers.unverified.append(n)

    for name in ("claims", "suggested", "formats", "unverified"):
        setattr(tiers, name, list(dict.fromkeys(getattr(tiers, name))))
    return tiers


def _groups_in(norm_text: str, table: dict[str, tuple[str, ...]]) -> set[str]:
    out = set()
    for key, aliases in table.items():
        for a in aliases:
            a_n = normalize(a)
            if (not a_n.isalnum() and a_n in norm_text) or _contains(norm_text, a):
                out.add(key)
                break
    return out


def _negated_terms(text: str) -> list[tuple[str, ...]]:
    """Key words of explicit negative constraints. Latin: the object ("without new libraries" → libraries).
    Arabic script: every content word, any of which may carry it ("بلا ما نذكر الثمن" → نذكر, الثمن)."""
    terms: list[tuple[str, ...]] = []
    for m in _NEGATION.finditer(text):
        # Quotes are not part of the word: "reading 'map'" must match `.map()` in the result.
        words = [w.strip("'’") for w in _TOKEN.findall(m.group(1))]
        words = [w for w in words if len(w) >= 4 and w.lower() not in _STOP]
        if not words:
            continue
        arabic = [w for w in words if _ARABIC_CHAR.search(w)]
        terms.append(tuple(arabic[:3]) if arabic else (words[-1],))
    return list(dict.fromkeys(terms))


def _constraint_kept(out_norm: str, term: tuple[str, ...]) -> bool:
    for w in term:
        if _contains(out_norm, w) or _contains(out_norm, w.rstrip("s")):
            return True
        if _ARABIC_CHAR.search(w) and len(stem := _arabic_stem(w)) >= 3 and stem in out_norm:
            return True
    return False


# ── intent preservation ───────────────────────────────────────────────────────
# The analyzer's primary action (intent.classify_action) must survive the rewrite. These checks catch the
# three ways it was seen to break in live testing: a request to build something turned into a request for
# a specification of it, questions to answer before any work starts when nothing required was missing, and
# prompts that say both "ask me first" and "assume and proceed".

_QUESTION_HEADING = re.compile(
    r"^\s*(?:#{1,6}\s*|\*\*\s*)?(?:clarifying questions|questions (?:to ask|for (?:me|the user))|open questions|"
    r"questions|questions de clarification|questions à poser|questions ouvertes|أسئلة توضيحية|أسئلة|"
    r"الأسئلة|as2ila)\s*(?:\*\*)?\s*:?\s*(?:\*\*)?\s*$",
    re.I | re.M,
)
_QUESTION_TAG = re.compile(r"<(clarifying_questions|questions)>(.*?)</\1>", re.S | re.I)
_HEADING = re.compile(r"^\s*(?:#{1,6}\s+\S|\*\*[^*\n]+\*\*\s*:?\s*$|<[a-z_]+>\s*$)", re.M)

# Asking the user before the work starts.
_ASK_FIRST = re.compile(
    r"\bask (?:me|the user|clarifying questions|(?:a few |some |any )?(?:clarifying )?questions)\b"
    r"|\bconfirm (?:with me )?before\b|\bbefore (?:you )?(?:start|begin|proceed)\w*,? (?:ask|confirm|check with)\b"
    r"|\bwait for (?:my|the user's) (?:answer|reply|input)"
    r"|\bpose[- ]?moi (?:des |quelques )?questions|\bdemande[- ]?moi\b"
    r"|\bavant de commencer,? (?:pose|demande|confirme|vérifie)"
    r"|اسألني|اطرح علي|اطرح عليّ|قبل البدء،? اسأل|سولني|swlni|soulni",
    re.I,
)
# Polite requests for information ("Please specify what data is available"). They also turn up inside drafted
# content ("Merci de préciser vos disponibilités" in an email), so they only count where the prompt is not
# carrying text the user wants written or rewritten.
_ASK_POLITE = re.compile(
    r"\bplease (?:specify|clarify|tell me|let me know|indicate)\b"
    r"|\b(?:merci de|veuillez|peux-tu|pouvez-vous) (?:préciser|indiquer|clarifier)\b"
    r"|يرجى تحديد|يرجى توضيح",
    re.I,
)
# Telling the assistant to fill gaps itself.
_PROCEED = re.compile(
    r"\b(?:state|list|note) (?:your |any )?assumptions?\b|\bmake (?:reasonable |sensible )?assumptions\b"
    r"|\bassume\b|\bproceed (?:with|on|using)\b|\bsensible defaults?\b"
    r"|\bhypothèses?\b|\bsuppose\b|\bvaleurs par défaut\b|افترض|افتراضات|فرضيات",
    re.I,
)
# A request verb followed within a few words by a stand-in deliverable.
_REQUEST_VERB = (
    r"(?:provide|write|create|produce|draft|give|prepare|deliver|start with|begin with|share|outline|define|"
    r"fournis|fournir|rédige|rédiger|propose|proposer|donne|établis|élabore|prépare|"
    r"قدم|قدّم|اكتب|أعط|اعط|ضع|أعد|اعد)"
)
_STAND_INS: dict[str, tuple[str, ...]] = {
    "execution": (
        "specification", "specifications", "spec", "requirements", "feature list", "list of features", "prd",
        "product brief", "architecture document", "design document", "implementation plan", "development plan",
        "roadmap", "outline", "spécification", "spécifications", "cahier des charges", "liste des fonctionnalités",
        "plan de développement", "plan d'implémentation", "feuille de route", "مواصفات", "متطلبات",
        "قائمة الميزات", "خارطة طريق",
    ),
    "generation": ("outline", "template", "trame", "modèle", "مخطط", "قالب"),
    "design": ("design brief", "creative brief", "brief", "questionnaire", "moodboard", "mood board",
               "cahier des charges", "استبيان"),
}  # fmt: skip
# Words that show the real deliverable is still requested next to a stand-in ("a short spec, then the code").
_DELIVERS: dict[str, tuple[str, ...]] = {
    "execution": (
        "code", "implement", "implementation", "runnable", "files", "html", "css",
        "build it", "build the", "implémente", "implémenter",
        "fonctionnel", "fichiers", "كود", "الكود", "شيفرة", "برمج", "ملفات",
    ),
    "generation": ("full text", "complete text", "final", "ready to", "texte complet", "version finale", "prêt à",
                   "كامل", "كاملة", "جاهز", "النص"),
    "design": ("svg", "image", "generate", "create the", "draw", "render", "génère", "dessine", "crée le",
               "crée la", "ارسم", "أنشئ", "صورة"),
}  # fmt: skip
_STAND_IN_RE: dict[str, re.Pattern[str]] = {
    act: re.compile(
        rf"(?<!\w){_REQUEST_VERB}(?!\w)(?:\W+\w+){{0,5}}?\W+("
        + "|".join(re.escape(n) for n in sorted(nouns, key=len, reverse=True))
        + r")(?!\w)",
        re.I,
    )
    for act, nouns in _STAND_INS.items()
}


_NEGATED_BEFORE = re.compile(
    r"(?:\b(?:do not|don't|dont|never|no need to|without|avoid|ne|n'|sans|jamais)\b"
    r"|(?<!\w)(?:لا|دون|بدون)(?!\w)|\bma\b)[^.\n]{0,20}$",
    re.I,
)


def asks_user_first(text: str, polite: bool = True) -> bool:
    """True when the text tells the assistant to ask the user something before doing the work. "Do not ask
    clarifying questions" is the opposite, so a negated match doesn't count."""
    matches = list(_ASK_FIRST.finditer(text)) + (list(_ASK_POLITE.finditer(text)) if polite else [])
    return any(not _NEGATED_BEFORE.search(text[max(0, m.start() - 40) : m.start()]) for m in matches)


def split_questions(optimized: str, original: str = "") -> tuple[str, list[str]]:
    """Move a questions section out of the prompt text. Questions belong in UNI's clarifying-questions list
    (shown to the user), not inside the prompt the user sends. Keeps a section the user wrote themself."""
    if _QUESTION_HEADING.search(original) or _QUESTION_TAG.search(original):
        return optimized, []
    found: list[str] = []
    text = optimized
    m = _QUESTION_TAG.search(text)
    if m:
        found += [ln for ln in m.group(2).splitlines() if ln.strip()]
        text = text[: m.start()] + text[m.end() :]
    m = _QUESTION_HEADING.search(text)
    if m:
        rest = text[m.end() :]
        nxt = _HEADING.search(rest)
        body = rest[: nxt.start()] if nxt else rest
        found += [ln for ln in body.splitlines() if ln.strip()]
        text = text[: m.start()] + (rest[nxt.start() :] if nxt else "")
    questions = [re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", q).strip() for q in found]
    questions = [q for q in questions if len(q) > 3]
    return (re.sub(r"\n{3,}", "\n\n", text).strip(), questions) if questions else (optimized, [])


def intent_issues(original: str, optimized: str, analysis: Analysis) -> list[Issue]:
    """Hard issues when the rewrite changes what the user asked to get back, or how missing input is handled."""
    issues: list[Issue] = []
    act = analysis.action
    src = normalize(original)
    pat = _STAND_IN_RE.get(act)
    if pat:
        hits = [m for m in pat.finditer(optimized) if not _contains(src, m.group(1).lower())]
        if hits:
            rest = pat.sub(" ", optimized).lower()
            if not any(_contains(rest, w) for w in _DELIVERS[act]):
                noun = hits[0].group(1)
                issues.append(
                    Issue(
                        "intent_downgraded",
                        "hard",
                        f"{act}->{noun.lower()}",
                        f"You asked for the {act_label(act)} itself, but the result asks for a {noun} instead.",
                        f"Ask for {_deliverable_hint(act)} itself, built now. A {noun} may only support it, never replace it.",
                    )
                )
    polite = act not in ("generation", "transformation")
    asks = asks_user_first(optimized, polite) and not asks_user_first(original, polite)
    if asks and _PROCEED.search(optimized):
        issues.append(
            Issue(
                "contradictory_instructions",
                "hard",
                "",
                "The result tells the assistant both to ask you questions first and to proceed on assumptions.",
                "Pick one: since "
                + (
                    "required input is missing, ask for it"
                    if analysis.blocking_inputs
                    else "nothing required is missing, remove the questions and write sensible choices for the open "
                    "details directly into the prompt"
                )
                + ". Remove the other instruction.",
            )
        )
    elif asks and not analysis.blocking_inputs:
        issues.append(
            Issue(
                "unneeded_questions",
                "hard",
                "",
                "The result makes the assistant ask you questions before doing the work, though nothing required is missing.",
                "Remove the questions to the user. Where a detail is open, write a sensible choice for it directly "
                "into the prompt, as part of the instruction.",
            )
        )
    return issues


def act_label(action: str) -> str:
    return {
        "execution": "working build",
        "generation": "finished content",
        "design": "design",
        "planning": "plan",
        "analysis": "analysis",
        "explanation": "explanation",
        "debugging": "fix",
        "transformation": "rewritten text",
    }.get(action, action)


def _deliverable_hint(action: str) -> str:
    return {
        "execution": "the working code and files",
        "generation": "the finished content",
        "design": "the design",
    }.get(action, "the deliverable")


# ── prompt quality: the result must be the instruction itself ─────────────────

_PROMPT_NOUN = r"(?:prompts?|برومبت|برومبتات)"
_USER_ASKS_PROMPT = re.compile(r"(?<!\w)(?:prompts?|برومبت\w*|بروم[پب]ت\w*)(?!\w)", re.I)
_PROMPT_REQUEST = re.compile(
    rf"(?<!\w)(?:{_REQUEST_VERB[3:-1]}|generate|génère|générer|craft|compose|formulate|formule|اصنع|أنشئ|انشئ)(?!\w)"
    rf"(?:\W+\w+){{0,4}}?\W+{_PROMPT_NOUN}(?!\w)"
    rf"|(?:deliver(?:able)?|livrable|output|sortie)\s*:\s*(?:\w+\s+){{0,2}}{_PROMPT_NOUN}(?!\w)",
    re.I,
)
_NOT_THIS = re.compile(
    r"(?:\bnot|\bno|\bnever|\binstead of|\brather than|\bpas|\bsans|\bau lieu d['’e]|\bplutôt que|لا|بدل)\s+(?:\S+\s+){0,2}$",
    re.I,
)
# Instructions about how UNI compiled the prompt, which mean nothing to the assistant that receives it.
_META = re.compile(
    r"\bstate (?:your |any |the )?assumptions?\b|\b(?:list|note) (?:your |any )?assumptions?\b"
    r"|\bmake (?:reasonable |sensible )?assumptions\b|\b(?:choose|use|pick|apply) (?:sensible|reasonable) defaults?\b"
    r"|\bdo(?:n't| not) ask (?:me |the user )?(?:any |for )?(?:clarifying |follow-up )?questions\b"
    r"|\b(?:no|without) (?:clarifying |follow-up )?questions\b|\bwithout (?:a )?plan(?:ning)?\b"
    r"|\b(?:do|start) the work (?:now|immediately)\b|\bdeliver (?:it |the result )?(?:now|immediately)\b"
    r"|\bthe user(?:'s)? (?:wants|asked|is asking|has requested|request|prompt|intent)\b"
    r"|\b(?:this|the) (?:optimi[sz]ed|original|rewritten) prompt\b|\bprompt engineer(?:ing)?\b"
    r"|\bexecution policy\b|\bintent contract\b"
    r"|\bwhat to hand back\b|\bnaming exactly what\b|\bthe final output must be a short paragraph\b"
    r"|\bsans plan\b|\bsans (?:les |aucune )?étapes\b|\bsans (?:poser de |aucune )?questions?\b"
    r"|\bne (?:me )?pose (?:pas|aucune) (?:de )?questions?\b|\b(?:énonce|indique|précise|liste) (?:tes|vos|les) hypothèses\b"
    r"|\b(?:fais|émets) des hypothèses\b|\bvaleurs par défaut (?:raisonnables|sensées)\b"
    r"|\bl['’]utilisateur (?:veut|souhaite|demande|a demandé)\b|\b(?:ce|le) prompt (?:optimisé|original|réécrit)\b"
    r"|(?:دون|بدون|بلا) (?:طرح )?أسئلة|اذكر (?:افتراضاتك|الافتراضات)",
    re.I,
)


def asks_for_a_prompt(text: str) -> bool:
    """True when the text asks the assistant to write a prompt (rather than to do the work)."""
    for m in _PROMPT_REQUEST.finditer(text):
        noun = m.start() + list(re.finditer(_PROMPT_NOUN, m.group(0), re.I))[-1].start()
        if not _NOT_THIS.search(text[max(0, noun - 40) : noun]):
            return True
    return False


def expects_prose(original: str, analysis: Analysis | None, platform: str = "generic") -> bool:
    """The format policy says this request reads best as one direct instruction, without headings."""
    if analysis is None:
        return False
    return is_prose(format_policy(analysis, platform))


def meta_phrases(original: str, optimized: str) -> list[str]:
    """Notes about how the prompt was written that the user didn't write themselves."""
    src = normalize(original)
    return list(dict.fromkeys(m.group(0) for m in _META.finditer(optimized) if not _contains(src, m.group(0))))


def quality_issues(original: str, optimized: str, analysis: Analysis | None) -> list[Issue]:
    """The result must be the final instruction: no request for a prompt, no compiler notes, no needless headings."""
    issues: list[Issue] = []
    if not _USER_ASKS_PROMPT.search(original) and asks_for_a_prompt(optimized):
        issues.append(
            Issue(
                "prompt_about_prompt",
                "hard",
                "",
                "The result asks the assistant to write a prompt, but you asked for the result itself.",
                "Ask for the deliverable itself (the image, video, text or code), described directly. "
                "Never ask the assistant to write a prompt.",
            )
        )
    meta = meta_phrases(original, optimized)
    if meta:
        found = ", ".join(f"“{p}”" for p in dict.fromkeys(meta[:3]))
        issues.append(
            Issue(
                "meta_leakage",
                "soft",
                found,
                f"The result contains notes about how it was written ({found}). They don't help the assistant.",
                f"Remove process notes ({found}). Write only what the assistant must produce and how it should look.",
            )
        )
    headings = len(_HEADING.findall(optimized))
    if headings >= 2 and not _HEADING.search(original) and expects_prose(original, analysis):
        issues.append(
            Issue(
                "section_overuse",
                "soft",
                str(headings),
                "The result splits a short request into sections. One direct instruction usually works better here.",
                "Rewrite as one direct instruction in plain sentences, without headings or tags.",
            )
        )
    return issues


# ── validation ────────────────────────────────────────────────────────────────


# A table, column or measure reference as DAX writes it: 'Date'[Date], Sales[Amount], [Total Sales].
_CODE_REF = re.compile(r"(?:'[^'\n]{1,60}'|(?<![\w'])[A-Za-z_]\w*)?\[[^\[\]\n]{1,60}\]")


def code_references(original: str, analysis: Analysis | None) -> list[str]:
    """The DAX-style references a data request names. Each one must come back exactly: 'Date'[Date] written as
    Date[Date] is another name in DAX (first live A/B run, 2026-11-27). Only for data requests in code, so audio
    tags and Markdown links elsewhere are not touched."""
    if analysis is None or "data" not in analysis.domains or analysis.modality != "code":
        return []
    return list(dict.fromkeys(m.group(0) for m in _CODE_REF.finditer(original)))


def validate(original: str, optimized: str, analysis: Analysis | None = None) -> Validation:
    src_lang = language_profile(original)
    if analysis is not None and analysis.language in _LANG_NAME and analysis.language != src_lang.primary:
        # A language the user set explicitly wins over detection.
        src_lang = LanguageProfile(analysis.language, src_lang.script, src_lang.mixed_fr_darija, src_lang.scores)
    out_lang = language_profile(optimized)
    out_norm = normalize(optimized)
    issues: list[Issue] = []

    ents = entities(original)
    for e in ents:
        group = _ALIAS_TO_GROUP.get(normalize(e))
        aliases = _GAZETTEER[group] if group is not None else (e,)
        kept = any(_contains(out_norm, a) for a in aliases)
        if not kept and out_lang.script != "latin" and not _ARABIC_CHAR.search(e):
            kept = _transliterated(e, optimized)
        if not kept:
            issues.append(
                Issue(
                    "entity_missing",
                    "hard",
                    e,
                    f"“{e}” from your prompt is missing in the result.",
                    f"Keep “{e}” exactly as the user wrote it.",
                )
            )

    for ref in code_references(original, analysis):
        if ref.lower() not in optimized.lower():
            issues.append(
                Issue(
                    "entity_missing",
                    "hard",
                    ref,
                    f"“{ref}” from your prompt is missing or changed in the result.",
                    f"Write “{ref}” exactly as the user wrote it, quotes and brackets included.",
                )
            )

    tiers = value_tiers(original, optimized)
    for dim, given, said in tiers.changed:
        label = _DIM_LABEL[dim]
        yours = " or ".join(_show(dim, g) for g in given)
        issues.append(
            Issue(
                "constraint_changed",
                "hard",
                f"{dim}:{said}",
                f"The result changes your {label}: you asked for {yours}, it says {said}.",
                f"Keep the user's {label} exactly ({yours}); replace “{said}” with it.",
            )
        )
    src_nums, out_nums = numbers(original), numbers(optimized)
    for n in src_nums:
        if n not in out_nums and n not in tiers.kept_by_value and n not in tiers.changed_numbers:
            issues.append(
                Issue(
                    "number_missing",
                    "hard",
                    n,
                    f"The number {n} from your prompt is missing in the result.",
                    f"Keep the number {n} and what it refers to.",
                )
            )
    if tiers.claims:
        shown = ", ".join(f"“{c}”" for c in tiers.claims[:5])
        issues.append(
            Issue(
                "claim_invented",
                "hard",
                ", ".join(tiers.claims[:5]),
                f"The result states facts you didn't give ({shown}). UNI can't check them, so they may be untrue.",
                f"Remove these unsupported claims: {shown}. Don't replace them with other figures; leave the "
                "fact out or describe it without a number.",
            )
        )
    if tiers.suggested:
        shown = ", ".join(tiers.suggested[:6])
        issues.append(
            Issue(
                "value_suggested",
                "soft",
                shown,
                f"UNI suggested settings you left open: {shown}. Change them if they don't fit.",
                "",
            )
        )
    if tiers.formats:
        shown = ", ".join(tiers.formats[:5])
        issues.append(
            Issue(
                "number_added_format",
                "soft",
                shown,
                f"The result suggests a length or format you didn't ask for ({shown}).",
                "Only keep length or format limits the user gave.",
            )
        )
    if tiers.unverified:
        shown = ", ".join(tiers.unverified[:5])
        issues.append(
            Issue(
                "number_unverified",
                "soft",
                shown,
                f"The result contains numbers you didn't write ({shown}). Check that they are right.",
                f"Remove numbers the user didn't give ({shown}) unless they are a standard setting for the task.",
            )
        )

    src_norm = normalize(original)
    for kind, table in (("currency_missing", _CURRENCIES), ("unit_missing", _UNITS)):
        missing = _groups_in(src_norm, table) - _groups_in(out_norm, table)
        if "duration" in tiers.kept_dims:
            missing -= {"minutes", "seconds"}  # the same duration in another unit (1 minute = 60 seconds)
        for g in sorted(missing):
            label = g if kind == "currency_missing" else {"percent": "%"}.get(g, g)
            issues.append(
                Issue(
                    kind,
                    "hard",
                    g,
                    f"The {'currency' if kind == 'currency_missing' else 'unit'} {label} from your prompt is missing.",
                    f"Keep the {'currency' if kind == 'currency_missing' else 'unit'} {label} with its number.",
                )
            )

    for term in _negated_terms(original):
        if not _constraint_kept(out_norm, term):
            label = " ".join(term)
            issues.append(
                Issue(
                    "constraint_missing",
                    "hard",
                    label,
                    f"Your constraint about “{label}” may have been dropped.",
                    f"Keep the user's constraint about “{label}”.",
                )
            )

    if not language_ok(src_lang, out_lang):
        want = _LANG_NAME[src_lang.primary]
        if src_lang.primary == "ary":
            want = "Moroccan Darija (Arabic or Latin script, as the user wrote)"
        issues.append(
            Issue(
                "wrong_language",
                "hard",
                f"{src_lang.primary}->{out_lang.primary}",
                f"Your prompt is in {_LANG_NAME[src_lang.primary]} but the result is in {_LANG_NAME[out_lang.primary]}.",
                f"Write the whole optimized prompt in {want}.",
            )
        )

    if src_lang.script == out_lang.script:
        src_words = {w for w in _TOKEN.findall(src_norm) if len(w) >= 4 and w not in _STOP}
        out_words = set(_TOKEN.findall(out_norm))
        if len(src_words) >= 4 and len(src_words & out_words) / len(src_words) < 0.25:
            issues.append(
                Issue(
                    "intent_drift",
                    "soft",
                    "",
                    "The result shares little wording with your prompt. Check it still asks for what you want.",
                    "Stay closer to the user's own request and wording.",
                )
            )

    if analysis is not None:
        issues.extend(intent_issues(original, optimized, analysis))
    issues.extend(quality_issues(original, optimized, analysis))

    return Validation(issues=issues, entities=ents, language=src_lang, output_language=out_lang)
