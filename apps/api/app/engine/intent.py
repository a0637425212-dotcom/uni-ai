"""Deterministic Intent Analyzer (spec §24).

Runs on every request, with or without an AI provider. It drives skill routing
(cheap, predictable, testable). In AI mode the model then refines it. Languages:
English (en), French (fr), Arabic (ar) and Moroccan Darija (ary), in Arabic
script or Latin "arabizi".

Besides the routing fields it works out the user's primary ACTION, the deliverable that action implies,
and whether missing input blocks the work. The compiler must keep all three (see `architect.intent_contract`
and the checks in `validation`), so "Build X" can't come back as "write a specification for X".

Actions:
  execution       build or implement a working thing (app, site, script, API, dashboard)
  generation      write or make finished content (letter, post, story, ad, image)
  design          produce a design (logo, interface, visual identity, poster)
  planning        a plan, schedule, roadmap or strategy
  analysis        analyse, compare, evaluate, research, with conclusions
  explanation     explain a concept or how something works
  debugging       find and fix a specific problem
  transformation  rewrite, translate, summarise or edit given text
The primary action is the earliest action verb in the prompt (so "Build a dashboard to analyse churn" is
execution). Generic verbs (write, create, make, sawb, اكتب...) take their class from what they act on:
"Create a logo" is design, "Write a business plan" planning, "Create a website" execution.
"""

import re
from dataclasses import dataclass, field

from app.engine.tools import detect_tools

_ARABIC = re.compile(r"[؀-ۿ]")
_WORD = re.compile(r"[\w'’-]+", re.UNICODE)

# Common Darija markers that Modern Standard Arabic / French / English text rarely contains.
_DARIJA_AR = {"بغيت", "ديال", "واش", "دابا", "شنو", "كيفاش", "علاش", "بزاف", "ديالي", "عافاك", "خاصني", "غادي", "ماشي", "فين"}
_DARIJA_LATIN = {
    "bghit",
    "bghina",
    "dyal",
    "dial",
    "wach",
    "daba",
    "chno",
    "chnou",
    "kifach",
    "3lach",
    "bzaf",
    "3afak",
    "khasni",
    "ghadi",
    "machi",
    "fin",
    "dir",
    "diri",
    "ktbli",
    "ktb",
    "sawb",
    "sawbli",
    "3tini",
    "chi",
    "liya",
    "lia",
    "mzyan",
    "zwin",
    "hna",
    "had",
    "hadchi",
}
_FRENCH = {
    "le",
    "la",
    "les",
    "des",
    "une",
    "un",
    "pour",
    "avec",
    "est",
    "je",
    "mon",
    "ma",
    "mes",
    "vous",
    "nous",
    "dans",
    "sur",
    "qui",
    "que",
    "pas",
    "du",
    "au",
    "aux",
    "et",
    "crée",
    "créer",
    "écris",
    "rédige",
    "fais",
    "aide",
    "moi",
    "notre",
    "votre",
}
_ENGLISH = {"the", "a", "an", "for", "with", "is", "i", "my", "you", "we", "in", "on", "to", "and", "of", "me", "please"}

TASK_KEYWORDS: dict[str, list[str]] = {
    "fix": [
        "fix",
        "debug",
        "error",
        "bug",
        "broken",
        "not working",
        "crash",
        "corrige",
        "répare",
        "bug",
        "صلح",
        "أصلح",
        "خطأ",
        "sle7",
        "makhdamch",
    ],
    "summarize": ["summarize", "summarise", "summary", "tl;dr", "résume", "résumé", "لخص", "ملخص", "lakhas"],
    "translate": ["translate", "traduis", "traduire", "ترجم", "terjem"],
    "rewrite": [
        "rewrite",
        "rephrase",
        "improve",
        "polish",
        "edit",
        "proofread",
        "réécris",
        "améliore",
        "reformule",
        "optimize",
        "optimise",
        "optimiser",
        "refactor",
        "أعد صياغة",
        "حسن",
        "صحح",
    ],
    "research": ["research", "investigate", "find sources", "sources", "recherche", "ابحث", "بحث", "b7ath"],
    "analyze": [
        "analyze",
        "analyse",
        "compare",
        "evaluate",
        "review",
        "assess",
        "audit",
        "analyser",
        "compare",
        "حلل",
        "قارن",
        "قيم",
    ],
    "plan": ["plan", "strategy", "roadmap", "schedule", "planifie", "stratégie", "خطة", "خطط", "استراتيجية"],
    "explain": [
        "explain",
        "what is",
        "how does",
        "why does",
        "teach me",
        "explique",
        "c'est quoi",
        "اشرح",
        "شرح",
        "chno howa",
        "kifach",
    ],
    "create": [
        "create",
        "write",
        "make",
        "generate",
        "design",
        "build",
        "draft",
        "compose",
        "produce",
        "develop",
        "crée",
        "créer",
        "écris",
        "rédige",
        "génère",
        "fais",
        "conçois",
        "développe",
        "اكتب",
        "أنشئ",
        "انشئ",
        "صمم",
        "اصنع",
        "دير",
        "سوب",
        "dir",
        "diri",
        "ktb",
        "ktbli",
        "sawb",
        "sawbli",
        "3mel",
    ],
}

DOMAIN_KEYWORDS: dict[str, list[str]] = {
    "marketing": [
        "ad",
        "ads",
        "advert",
        "advertisement",
        "campaign",
        "slogan",
        "tagline",
        "seo",
        "social media",
        "instagram",
        "tiktok",
        "marketing",
        "copy",
        "publicité",
        "pub",
        "campagne",
        "إعلان",
        "اعلان",
        "حملة",
        "تسويق",
        "i3lan",
    ],
    "brand": ["brand", "branding", "luxury", "perfume", "fragrance", "marque", "luxe", "parfum", "علامة", "عطر", "براند"],
    "software": [
        "code",
        "function",
        "api",
        "react",
        "python",
        "javascript",
        "typescript",
        "database",
        "bug",
        "deploy",
        "backend",
        "frontend",
        "app",
        "script",
        "component",
        "server",
        "كود",
        "برمجة",
    ],
    # Analytics and BI: the query languages, the tools and the modelling words. Bare "data" or "model" are left
    # out on purpose ("a post about our data team", "model photoshoot").
    "data": [
        "sql",
        "dax",
        "power bi",
        "powerbi",
        "power query",
        "tmdl",
        "pbip",
        "semantic model",
        "data model",
        "star schema",
        "snowflake schema",
        "fact table",
        "dimension table",
        "date table",
        "data warehouse",
        "etl",
        "pandas",
        "dataframe",
        "dataset",
        "data analysis",
        "data analyst",
        "pivot table",
        "sqlite",
        "postgres",
        "postgresql",
        "mysql",
        "bigquery",
        "duckdb",
        "sql server",
        "t-sql",
        "modèle sémantique",
        "modèle de données",
        "schéma en étoile",
        "modèle en étoile",
        "table de faits",
        "table de dates",
        "entrepôt de données",
        "analyse de données",
        "jeu de données",
        "tableau croisé dynamique",
        "requête sql",
        "استعلام",
        "تحليل البيانات",
    ],
    # Machine learning and LLM systems.
    "ai": [
        "machine learning",
        "deep learning",
        "ml model",
        "neural network",
        "train a model",
        "model training",
        "classifier",
        "classification model",
        "regression model",
        "predictive model",
        "feature engineering",
        "data leakage",
        "overfitting",
        "cross-validation",
        "cross validation",
        "hyperparameter",
        "rag",
        "retrieval-augmented",
        "retrieval augmented",
        "embeddings",
        "vector database",
        "vector store",
        "llm",
        "fine-tune",
        "fine-tuning",
        "fine tune",
        "predict churn",
        "churn model",
        "prédire le churn",
        "apprentissage automatique",
        "modèle prédictif",
        "entraîner un modèle",
        "entraîne un modèle",
        "fuite de données",
        "surapprentissage",
        "validation croisée",
        "تعلم الآلة",
        "التعلم الآلي",
    ],
    "design": ["logo", "ui", "ux", "interface", "layout", "mockup", "wireframe", "design system", "figma", "واجهة", "تصميم"],
    "creative": [
        "image",
        "illustration",
        "photo",
        "video",
        "story",
        "poem",
        "film",
        "music",
        "concept",
        "moodboard",
        "صورة",
        "فيديو",
        "قصة",
    ],
    "business": [
        "business",
        "startup",
        "market",
        "pricing",
        "revenue",
        "investor",
        "pitch",
        "business plan",
        "competitors",
        "entreprise",
        "marché",
        "تجارة",
        "مشروع",
        "السوق",
    ],
    "research": [
        "research",
        "study",
        "paper",
        "thesis",
        "literature",
        "evidence",
        "sources",
        "recherche",
        "étude",
        "بحث",
        "دراسة",
    ],
    "writing": [
        "essay",
        "article",
        "blog",
        "email",
        "letter",
        "cover letter",
        "report",
        "speech",
        "dissertation",
        "lettre",
        "مقال",
        "رسالة",
    ],
    "education": ["lesson", "course", "quiz", "exam", "students", "teach", "cours", "درس", "امتحان"],
}

DELIVERABLES: list[tuple[list[str], str]] = [
    (
        [
            "data model",
            "star schema",
            "semantic model",
            "modèle en étoile",
            "schéma en étoile",
            "modèle sémantique",
            "modèle de données",
        ],
        "data model",
    ),  # fmt: skip
    (["ad", "ads", "advert", "advertisement", "publicité", "pub", "إعلان", "اعلان", "i3lan"], "advertisement"),
    (["slogan", "tagline", "accroche", "شعار"], "slogan options"),
    (["email", "newsletter", "e-mail"], "email"),
    (["post", "caption", "tweet", "thread"], "social media post"),
    (["essay", "article", "blog", "مقال"], "article"),
    (["plan", "strategy", "roadmap", "خطة"], "plan"),
    (["table", "tableau", "جدول"], "table"),
    (["video script", "youtube script", "voiceover script", "script vidéo", "scénario", "storyboard"], "video script"),
    (["component", "function", "code", "script", "api", "query"], "code"),
    (["report", "rapport", "تقرير"], "report"),
    (["summary", "résumé", "ملخص"], "summary"),
]

_CONSTRAINT_PATTERNS = [
    re.compile(r"\b(?:max(?:imum)?|under|less than|at most|no more than|up to|moins de|maximum)\s+\d+\s*\w+", re.I),
    re.compile(
        r"\b\d+\s*(?:words?|characters?|chars?|sentences?|lines?|paragraphs?|options?|ideas?|variants?|versions?|seconds?|minutes?|slides?|mots?|caractères?|phrases?|كلمة|كلمات)\b",
        re.I,
    ),
    re.compile(r"\b(?:without|avoid|no|don't|do not|sans|éviter|بدون)\s+[\w'’ -]{2,40}", re.I),
    re.compile(r"\b(?:in|en)\s+(?:english|french|arabic|darija|anglais|français|arabe)\b", re.I),
    re.compile(r"\b(?:tone|ton)\s*[:=]?\s*[\w-]+", re.I),
]


@dataclass
class Analysis:
    language: str
    task_type: str
    domains: list[str]
    deliverable: str
    complexity: str
    constraints: list[str]
    word_count: int
    tokens: set[str] = field(default_factory=set)
    # Intent preservation (see the module docstring).
    action: str = "generation"
    action_verb: str = ""  # the user's own word for it, as written ("Build", "sawbli", "اكتب")
    action_object: str = ""  # the object noun that decided the class, if any ("dashboard", "logo")
    blocking_inputs: list[str] = field(default_factory=list)  # input the task needs but the prompt lacks
    # What the user wants handed back: text, code, image, video, motion or audio (see detect_modality).
    modality: str = "text"
    wants_prompt: bool = False  # the user asked for a prompt ("write me a Midjourney prompt for...")
    user_structure: bool = False  # the user wrote several lines or asked for sections themselves
    tools: list[str] = field(default_factory=list)  # professional tools the request names (tools.json ids)

    @property
    def execution_policy(self) -> str:
        """ "ask_first" only when required input is missing; otherwise proceed on stated assumptions."""
        return "ask_first" if self.blocking_inputs else "proceed"

    @property
    def primary_domain(self) -> str:
        return self.domains[0] if self.domains else "general"


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


def phrase_pattern(phrase: str) -> re.Pattern[str]:
    body = r"\s+".join(re.escape(p) for p in phrase.split())
    return re.compile(rf"(?<![\w]){body}(?![\w])", re.UNICODE)


_pattern_cache: dict[str, re.Pattern[str]] = {}


def contains(text_norm: str, phrase: str) -> bool:
    # Arabic attaches articles, prepositions and case endings to words (الإعلان, بإعلان, إعلانا),
    # so word boundaries miss real matches. Arabic-script keywords use substring matching.
    if _ARABIC.search(phrase):
        return phrase in text_norm
    pat = _plural_cache.get(phrase)
    if pat is None:
        pat = _plural_cache[phrase] = _plural_pattern(phrase)
    return pat.search(text_norm) is not None


_plural_cache: dict[str, re.Pattern[str]] = {}


def _plural_pattern(phrase: str) -> re.Pattern[str]:
    """Like phrase_pattern, but the last word also matches its plural or singular ("headline" finds
    "headlines", "videos" finds "video"). Only for Latin words of three letters or more."""
    words = phrase.split()
    last = words[-1]
    if len(last) >= 3 and re.fullmatch(r"[a-zà-öø-ÿ'’-]+", last):
        stem = last[:-1] if last.endswith("s") and not last.endswith("ss") else last
        body = r"\s+".join(re.escape(w) for w in words[:-1])
        tail = re.escape(stem) + (r"(?:s|es)?" if stem == last else r"(?:s|es)?")
        body = f"{body}\\s+{tail}" if body else tail
        return re.compile(rf"(?<![\w]){body}(?![\w])", re.UNICODE)
    return phrase_pattern(phrase)


ACTIONS = (
    "execution",
    "generation",
    "design",
    "planning",
    "analysis",
    "explanation",
    "debugging",
    "transformation",
)

# Verbs that name the action directly, in en / fr / ar / Darija (Arabic and Latin script).
ACTION_VERBS: dict[str, list[str]] = {
    "debugging": [
        "fix",
        "debug",
        "troubleshoot",
        "repair",
        "corrige",
        "corriger",
        "répare",
        "réparer",
        "débogue",
        "déboguer",
        "dépanne",
        "صلح",
        "أصلح",
        "اصلح",
        "sle7",
        "sl7",
        "sali7",
        "solve",
        "resolve",
        "résous",
        "résoudre",
        "حل المشكلة",
        "حل مشكلة",
        "حل هذا",
        "حل الخطأ",
        "7el",
        "7ell",
    ],
    "transformation": [
        "summarize",
        "summarise",
        "translate",
        "rewrite",
        "rephrase",
        "paraphrase",
        "proofread",
        "shorten",
        "condense",
        "résume",
        "résumer",
        "traduis",
        "traduire",
        "réécris",
        "réécrire",
        "reformule",
        "reformuler",
        "raccourcis",
        # Improving code the user gives: the result is that code, improved (see _CODE_EDIT_VERBS).
        "optimize",
        "optimise",
        "optimiser",
        "refactor",
        "refactorise",
        "refactoriser",
        "speed up",
        "accélère",
        "accélérer",
        "لخص",
        "ترجم",
        "أعد صياغة",
        "اعد صياغة",
        "أعد كتابة",
        "transcribe",
        "transcris",
        "transcrire",
        "lakhas",
        "lakhes",
        "terjem",
        "tarjem",
        "3awed kteb",
        "3awd kteb",
    ],
    "explanation": [
        "explain",
        "teach me",
        "help me understand",
        "what is",
        "what are",
        "how does",
        "how do",
        "why does",
        "why is",
        "explique",
        "expliquer",
        "c'est quoi",
        "qu'est-ce que",
        "comment fonctionne",
        "اشرح",
        "ما هو",
        "ما هي",
        "كيف يعمل",
        "chno howa",
        "chno hiya",
        "chnou howa",
        "fhmni",
        "fahmni",
    ],
    "analysis": [
        "analyze",
        "analyse",
        "compare",
        "evaluate",
        "assess",
        "audit",
        "investigate",
        "benchmark",
        "analyser",
        "analysez",
        "comparer",
        "évalue",
        "évaluer",
        "étudie",
        "حلل",
        "قارن",
        "قيم",
        "ابحث",
        "7alel",
        "qaren",
    ],
    "planning": ["plan", "schedule", "map out", "planifie", "planifier", "organise", "خطط", "نظم"],
    "design": ["design", "conçois", "concevoir", "dessine", "صمم", "sammem"],
    "execution": [
        "build",
        "implement",
        "develop",
        "code",
        "program",
        "deploy",
        "scaffold",
        "set up",
        "automate",
        "automatise",
        "automatiser",
        # Training a model is building one; "train my team" is not, so only these phrases count.
        "train a model",
        "train an ml model",
        "train a machine learning model",
        "train a classifier",
        "train a churn model",
        "fine-tune",
        "fine tune",
        "finetune",
        "entraîne un modèle",
        "entraîner un modèle",
        "entraine un modele",
        "construis",
        "construire",
        "développe",
        "développer",
        "implémente",
        "implémenter",
        "programme",
        "برمج",
        "طور",
        "ابن",
        "ابني",
        "bni",
        "bnili",
    ],
    "generation": [
        "write",
        "draft",
        "compose",
        "generate",
        "create",
        "make",
        "produce",
        "craft",
        "give me",
        "écris",
        "écrire",
        "rédige",
        "rédiger",
        "génère",
        "générer",
        "crée",
        "créer",
        "fais",
        "faire",
        "produis",
        "propose",
        "donne-moi",
        "اكتب",
        "أنشئ",
        "انشئ",
        "اصنع",
        "اعمل",
        "ضع",
        "أعطني",
        "اعطني",
        "ktb",
        "ktbli",
        "kteb",
        "sawb",
        "sawbli",
        "dir",
        "diri",
        "3mel",
        "3mal",
        "3tini",
    ],
}

# Words that are also common nouns ("my plan", "the code", "une analyse") count as the action verb only
# where a verb is expected: at the start of a sentence or after "please", "can you", "help me", "to"...
_AMBIGUOUS_VERBS = {
    "plan",
    "design",
    "code",
    "program",
    "programme",
    "schedule",
    "audit",
    "benchmark",
    "analyse",
    "compare",
    "make",
    "draft",
    "propose",
    "faire",
    "dir",
    "fais",
    "write",
}
_VERB_CONTEXT = re.compile(
    r"(?:^|[.!?\n:;]\s*|\b(?:please|pls|can you|could you|would you|will you|help me|i want you to|i need you to|"
    r"i want to|i need to|let's|lets|to|and|then|also|now|svp|stp|peux-tu|pourrais-tu|pouvez-vous|aide-moi à|"
    r"aidez-moi à|merci de|je veux|j'aimerais|il faut|bghit|bghina|3afak|عافاك|بغيت|من فضلك|ممكن|أريد|اريد)\s+)$"
)

# What a generic verb acts on decides its class. The earliest object noun after the verb wins.
_OBJECTS: list[tuple[str, list[str]]] = [
    (
        "planning",
        [
            "business plan",
            "plan",
            "roadmap",
            "strategy",
            "schedule",
            "timeline",
            "itinerary",
            "planning",
            "stratégie",
            "feuille de route",
            "programme de",
            "calendrier",
            "خطة",
            "استراتيجية",
            "جدول زمني",
        ],
    ),
    (
        "design",
        [
            "logo",
            "mockup",
            "wireframe",
            "ui",
            "ux",
            "user interface",
            "interface",
            "visual identity",
            "icon",
            "poster",
            "flyer",
            "banner",
            "maquette",
            "identité visuelle",
            "affiche",
            "هوية بصرية",
            "ملصق",
            "واجهة",
        ],
    ),
    (
        "analysis",
        ["analysis", "comparison", "audit", "swot", "analyse", "comparaison", "تحليل", "مقارنة", "tahlil", "ta7lil"],
    ),
    (
        "execution",
        [
            "saas",
            "dashboard",
            "app",
            "application",
            "website",
            "web site",
            "web app",
            "landing page",
            "web page",
            "api",
            "backend",
            "frontend",
            "script",
            "function",
            "component",
            "extension",
            "plugin",
            "bot",
            "chatbot",
            "cli",
            "game",
            "program",
            "software",
            "tool",
            "platform",
            "microservice",
            "crud",
            "site web",
            "site",
            "page web",
            "tableau de bord",
            "appli",
            "logiciel",
            "jeu",
            "موقع",
            "تطبيق",
            "لوحة تحكم",
            "برنامج",
            "سكريبت",
        ],
    ),
    (
        "generation",
        [
            "email",
            "e-mail",
            "letter",
            "cover letter",
            "post",
            "caption",
            "article",
            "blog",
            "story",
            "poem",
            "speech",
            "ad",
            "advert",
            "slogan",
            "newsletter",
            # A script for a video or a voice is text to write, not a program.
            "video script",
            "youtube script",
            "tiktok script",
            "voiceover script",
            "voice-over script",
            "ad script",
            "script vidéo",
            "scénario",
            "storyboard",
            "screenplay",
            # Data deliverables: the closing names them ("Give the finished DAX measure").
            "dax measure",
            "measure",
            "calculated column",
            "sql query",
            "query",
            "data model",
            "star schema",
            "semantic model",
            "mesure dax",
            "mesure",
            "colonne calculée",
            "requête sql",
            "modèle en étoile",
            "schéma en étoile",
            "modèle sémantique",
            "modèle de données",
            "lettre",
            "histoire",
            "poème",
            "مقال",
            "قصة",
            "رسالة",
            "إعلان",
        ],
    ),
]

# Deictic references to input the user hasn't pasted ("fix my code", "résume ce document").
_REFERENCE = re.compile(
    r"\b(?:this|the following|below|attached|my|our)\s+(?:\w+\s+)?"
    r"(code|text|email|e-mail|document|doc|file|paragraph|essay|article|message|function|script|contract|cv|resume|"
    r"report|letter|sentence|page|component|query|measure|formula)\b"
    r"|\b(?:ce|cet|cette|ces|le|la|mon|ma|mes|notre)\s+(?:\w+\s+)?"
    r"(code|texte|email|mail|document|fichier|paragraphe|message|contrat|cv|rapport|lettre|phrase|fonction|script|"
    r"requête|requete|mesure|formule)\b"
    r"|\bhad\s+(?:l|el|al)?\s*(code|text|texte|message|email|document|fichier)\b",
    re.I,
)
_REFERENCE_AR = re.compile(
    r"(?:هذا|هذه|التالي|التالية|المرفق|ديالي)\s*(?:ال)?(نص|كود|رسالة|ملف|وثيقة|مقال|فقرة|جملة|بريد|استعلام)"
    r"|(?:ال)?(نص|كود|رسالة|ملف|وثيقة|مقال|فقرة|جملة|استعلام)\s*(?:هذا|هذه|التالي|التالية|المرفق|ديالي)"
)
_LABELS = {
    "code": "the code",
    "text": "the text",
    "texte": "the text",
    "email": "the email",
    "e-mail": "the email",
    "mail": "the email",
    "document": "the document",
    "doc": "the document",
    "file": "the file",
    "fichier": "the file",
    "message": "the message",
    "essay": "the essay",
    "article": "the article",
    "function": "the code",
    "fonction": "the code",
    "script": "the code",
    "component": "the code",
    "query": "the query",
    "requête": "the query",
    "requete": "the query",
    "استعلام": "the query",
    "measure": "the measure",
    "mesure": "the measure",
    "formula": "the formula",
    "formule": "the formula",
    "contract": "the contract",
    "contrat": "the contract",
    "cv": "the CV",
    "resume": "the CV",
    "report": "the report",
    "rapport": "the report",
    "letter": "the letter",
    "lettre": "the letter",
    "paragraph": "the text",
    "paragraphe": "the text",
    "sentence": "the text",
    "phrase": "the text",
    "page": "the page",
    "نص": "the text",
    "كود": "the code",
    "رسالة": "the message",
    "ملف": "the file",
    "وثيقة": "the document",
    "مقال": "the article",
    "فقرة": "the text",
    "جملة": "the text",
    "بريد": "the email",
}
# Actions that work on input the user supplies.
_NEEDS_INPUT = {"debugging", "transformation", "analysis"}
# A reported fault with no action verb ("My app crashes when I open the camera") asks for a fix.
_PROBLEM = [
    "crash", "crashes", "crashing", "error", "bug", "broken", "not working", "doesn't work", "does not work",
    "plante", "erreur", "ne marche pas", "ne fonctionne pas", "يتوقف", "خطأ", "لا يعمل", "ma khdamch",
    "makhdamch", "kaytplanta",
]  # fmt: skip
_QUESTION_START = re.compile(r"(why|how|what|pourquoi|comment|علاش|كيف|لماذا|wach|kifach)\b")


def _phrase_regex(phrase: str) -> re.Pattern[str]:
    pat = _pattern_cache.get(phrase)
    if pat is None:
        pat = _pattern_cache[phrase] = phrase_pattern(phrase)
    return pat


def _find(norm: str, phrase: str) -> int:
    """Position of `phrase` in normalized text (word-bounded for Latin script), or -1."""
    if _ARABIC.search(phrase):
        return norm.find(phrase)
    m = _phrase_regex(phrase).search(norm)
    return m.start() if m else -1


def _verb_at(norm: str, phrase: str) -> int:
    """Earliest position where `phrase` is used as a verb, or -1."""
    if _ARABIC.search(phrase):
        return norm.find(phrase)
    for m in _phrase_regex(phrase).finditer(norm):
        if phrase not in _AMBIGUOUS_VERBS or _VERB_CONTEXT.search(norm[: m.start()]):
            return m.start()
    return -1


def _object_class(text: str) -> tuple[str | None, str]:
    """Class implied by what the request acts on: the earliest object noun in `text` wins."""
    best: tuple[int, str | None, str] = (10**9, None, "")
    for cls, nouns in _OBJECTS:
        for n in nouns:
            i = _find(text, n)
            if 0 <= i < best[0] or (i == best[0] and len(n) > len(best[2])):
                best = (i, cls, n)
    if best[2] in ("script", "سكريبت") and _SCRIPT_FOR_MEDIA.search(text[best[0] : best[0] + 60]):
        return "generation", best[2]  # "a script for my YouTube video" is text to write
    if best[1] == "execution":
        media = _media_for_destination(text, best[0])
        if media:
            return "generation", media  # "a photo of a mug for my shop's website": the photo is the work
    return best[1], best[2]


# "for my website", "pour le site web de", "on our landing page": what comes after names where the work goes.
_DESTINATION = re.compile(r"(?<!\w)(?:for|on|to|in|into|pour|sur|dans|à|au|aux|de|du|des|ل|على|في)(?!\w)")


def _media_for_destination(text: str, product_at: int) -> str:
    """A media noun before a software noun, joined by a preposition, means the media is the deliverable and the
    software is where it will be used ("hero image for my website"). "An image gallery website" stays software."""
    best: tuple[int, str] = (10**9, "")
    for modality, nouns in _MODALITY_NOUNS:
        if modality not in _MEDIA:
            continue
        for n in nouns:
            i = _find(text, n)
            if 0 <= i < product_at and i < best[0]:
                best = (i, n)
    if not best[1]:
        return ""
    between = text[best[0] + len(best[1]) : product_at]
    return best[1] if _DESTINATION.search(between) else ""


# A "fix" whose object is writing, not software.
_TEXT_FIX = re.compile(
    r"(?<!\w)(?:grammar|typos?|spelling|punctuation|wording|phrasing|sentences?|paragraphs?|essay|email|e-mail|"
    r"letter|cv|resume|translation|grammaire|orthographe|fautes?|texte|phrases?|paragraphes?|lettre|"
    r"الأخطاء الإملائية|النص|الرسالة)(?!\w)"
)
_CODE_FIX = re.compile(
    r"(?<!\w)(?:code|bug|bugs|error|errors|exception|function|script|app|api|query|server|crash\w*|"
    r"erreur|fonction|كود|خطأ)(?!\w)"
)


_SCRIPT_FOR_MEDIA = re.compile(
    r"(?<!\w)(?:video|vidéo|youtube|tiktok|reels?|podcast|ad|pub|film|scene|scène|voice-?over|voix off|فيديو)(?!\w)"
)


# What the user wants handed back. The earliest noun after the action verb decides; at the same position the
# longer phrase wins ("video script" is text, "logo animation" is motion).
_MODALITY_NOUNS: list[tuple[str, list[str]]] = [
    (
        "text",
        [
            "script", "video script", "youtube script", "tiktok script", "voiceover script", "voice-over script",
            "ad script", "script vidéo", "scénario", "storyboard", "screenplay", "caption", "captions", "légende",
            "title", "titre", "description", "hook", "hooks", "lyrics", "paroles", "copy", "ad copy", "text",
            "texte", "post", "email", "e-mail", "article", "slogan", "tagline", "headline", "accroche", "سيناريو",
            "نص", "summary", "résumé", "ملخص", "report", "rapport", "transcript", "transcription",
            "brand voice", "tone of voice", "voice and tone", "voix de marque", "ton de la marque",
        ],
    ),
    (
        "audio",
        [
            "voiceover", "voice-over", "voice over", "voix off", "voix-off", "jingle", "sound effect", "sound effects",
            "sfx", "sound design", "soundtrack", "background music", "music track", "ambient sound", "audio",
            "text-to-speech", "tts", "تعليق صوتي", "voice", "voix", "narrator voice", "sound", "effet sonore", "bruitage", "صوت",
        ],
    ),
    (
        "video",
        [
            "video", "videos", "vidéo", "vidéos", "clip", "reel", "reels", "short film", "footage", "b-roll",
            "trailer", "teaser", "spot publicitaire", "tv spot", "image-to-video", "text-to-video",
            "animate this photo", "animate this image", "animate my photo", "anime cette photo", "animer cette photo",
            "animer cette image", "فيديو",
        ],
    ),
    (
        "motion",
        [
            "motion design", "motion graphics", "motion graphic", "logo reveal", "logo animation", "animated logo",
            "logo animé", "animation de logo", "animation du logo", "kinetic typography", "kinetic type",
            "typographie cinétique", "lottie", "after effects", "intro animation", "title animation",
            "title sequence", "animated intro", "animate", "animer",
        ],
    ),
    (
        "image",
        [
            "image", "images", "illustration", "photo", "photos", "photograph", "photography", "picture", "poster",
            "posters", "affiche", "flyer", "banner", "bannière", "logo", "icon", "icons", "app icon", "favicon", "artwork",
            "painting",
            "peinture", "drawing", "dessin", "render", "3d render", "wallpaper", "portrait", "packshot",
            "product shot", "product photo", "key visual", "thumbnail", "miniature", "visuel", "صورة", "صور", "ملصق",
        ],
    ),
    (
        "code",
        [
            "ui", "ux", "user interface", "interface", "wireframe", "mockup", "maquette", "dashboard", "landing page",
            "website", "web page", "app", "application", "site web", "page web", "tableau de bord", "واجهة", "موقع",
            "تطبيق",
            # Query and formula languages: a DAX measure or a SQL query is code to run, not text.
            "dax", "dax measure", "mesure dax", "calculated column", "colonne calculée", "sql", "sql query",
            "requête sql", "power query", "m query", "tmdl", "stored procedure", "procédure stockée", "استعلام",
        ],
    ),
]  # fmt: skip
_MEDIA = ("image", "video", "motion", "audio")
# Improving code the user gives returns that code: "optimize this SQL query" is code, "optimize my bio" is text.
_CODE_EDIT_VERBS = {
    "optimize", "optimise", "optimiser", "refactor", "refactorise", "refactoriser", "speed up", "accélère", "accélérer",
}  # fmt: skip
_CODE_OBJECT = re.compile(
    r"(?<!\w)(?:code|query|queries|sql|dax|measures?|functions?|script|component|regex|requêtes?|requetes?|mesures?|"
    r"fonctions?|formula|formule|كود|استعلام)(?!\w)"
)


def detect_modality(norm: str, action: str, verb: str, domains: list[str]) -> str:
    """text | code | image | video | motion | audio: what the user wants handed back."""
    if action in ("execution", "debugging"):
        return "code"
    start = max(0, _verb_at(norm, normalize(verb))) if verb else 0
    after = norm[start:]
    if action == "transformation" and normalize(verb) in _CODE_EDIT_VERBS and _CODE_OBJECT.search(after[:80]):
        return "code"
    if action in ("analysis", "explanation", "planning", "transformation"):
        return "text"
    best: tuple[int, str, str] = (10**9, "", "")
    for modality, nouns in _MODALITY_NOUNS:
        for n in nouns:
            i = _find(after, n)
            if 0 <= i < best[0] or (i == best[0] and len(n) > len(best[2])):
                best = (i, modality, n)
    if best[1]:
        return best[1]
    if "software" in domains:
        return "code"
    return "image" if action == "design" else "text"


_PROMPT_WORD = re.compile(r"(?<!\w)(?:prompts?|برومبت\w*|بروم[پب]ت\w*)(?!\w)", re.I)
_NOT_PROMPT = re.compile(
    r"(?:\bnot|\bno|\bnever|\bwithout|\binstead of|\brather than|\bpas|\bsans|\bau lieu d['’e]|\bplutôt que|لا|بدل)"
    r"\s+(?:\S+\s+){0,2}$",
    re.I,
)


def asks_for_prompt(prompt: str) -> bool:
    """The user asked for a prompt to use elsewhere ("write me a Midjourney prompt for..."), not for the result."""
    for m in _PROMPT_WORD.finditer(prompt):
        if not _NOT_PROMPT.search(prompt[max(0, m.start() - 40) : m.start()]):
            return True
    return False


_USER_SECTIONS = re.compile(
    r"\b(?:sections?|headings?|headers?|titres?|intertitres?|structure[sd]?|outline|plan détaillé|template|"
    r"markdown|xml)\b|عناوين|أقسام",
    re.I,
)


def prompt_span(prompt: str, phrase: str) -> str:
    """The user's own spelling of a phrase found in the normalized prompt (keeps their capitalization)."""
    m = re.search(r"\s+".join(re.escape(p) for p in phrase.split()), prompt, re.I)
    return m.group(0) if m else phrase


def classify_action(prompt: str) -> tuple[str, str, str]:
    """(action, the user's verb as written, deciding object noun). See the module docstring."""
    norm = normalize(prompt)
    hits: list[tuple[int, int, str, str]] = []  # (position, -length, action, verb)
    for action, verbs in ACTION_VERBS.items():
        for v in verbs:
            i = _verb_at(norm, v)
            if i >= 0:
                hits.append((i, -len(v), action, v))
    if hits:
        pos, neg_len, action, verb = min(hits)
        after = norm[pos - neg_len :][:120]  # what the verb acts on
        if action in ("generation", "execution"):
            cls, noun = _object_class(after)
            if action == "execution" and cls in (None, "generation"):
                return "execution", prompt_span(prompt, verb), noun  # "build"/"develop" make a working thing
            return cls or "generation", prompt_span(prompt, verb), noun
        if action == "debugging" and _TEXT_FIX.search(after[:60]) and not _CODE_FIX.search(norm):
            return "transformation", prompt_span(prompt, verb), ""  # "fix the grammar in my email" rewrites text
        return action, prompt_span(prompt, verb), ""
    # No action verb ("I need a website for my café", "bghit logo"): a reported fault asks for a fix; otherwise
    # the object decides; a question explains.
    if any(_find(norm, w) >= 0 for w in _PROBLEM):
        return "debugging", "", ""
    cls, noun = _object_class(norm)
    if cls:
        return cls, "", noun
    if norm.rstrip().endswith("?") or _QUESTION_START.match(norm):
        return "explanation", "", ""
    return "generation", "", ""


def blocking_inputs(prompt: str, action: str) -> list[str]:
    """Input the task needs but the prompt doesn't contain: "fix my code" with no code, "résume ce document"
    with no document. Not blocking when the content is there (after a colon, in a code block, or a long prompt)."""
    if action not in _NEEDS_INPUT:
        return []
    text = prompt.strip()
    if "```" in text or len(_WORD.findall(text)) > 60:
        return []
    tail = text.split(":", 1)[1] if ":" in text else ""
    if len(tail.strip()) >= 25:
        return []
    found: list[str] = []
    for m in _REFERENCE.finditer(text):
        word = next(g for g in m.groups() if g).lower()
        found.append(_LABELS.get(word, f"the {word}"))
    for m in _REFERENCE_AR.finditer(text):
        word = next((g for g in m.groups() if g), None)
        if word in _LABELS:
            found.append(_LABELS[word])
    return list(dict.fromkeys(found))


def detect_language(text: str) -> str:
    words = [w.lower() for w in _WORD.findall(text)]
    if not words:
        return "en"
    arabic_chars = len(_ARABIC.findall(text))
    letters = sum(ch.isalpha() for ch in text) or 1
    if arabic_chars / letters > 0.3:
        return "ary" if any(w in _DARIJA_AR for w in words) else "ar"
    darija = sum(w in _DARIJA_LATIN for w in words) + sum(bool(re.search(r"[a-z][379][a-z]?", w)) for w in words)
    fr = sum(w in _FRENCH for w in words) + sum(1 for w in words if re.search(r"[éèêàçùâîô]", w))
    en = sum(w in _ENGLISH for w in words)
    if darija >= 2 and darija >= fr and darija >= en:
        return "ary"
    if fr > en:
        return "fr"
    return "en"


_MEDIA_DELIVERABLE = {"video": "video", "motion": "animation", "audio": "audio", "code": "code"}
# Code deliverables named by the object the verb acts on (intent._OBJECTS).
_CODE_DELIVERABLE = {
    "dax measure": "DAX measure", "mesure dax": "DAX measure", "measure": "measure", "mesure": "measure",
    "calculated column": "calculated column", "colonne calculée": "calculated column", "sql query": "SQL query",
    "requête sql": "SQL query", "query": "query",
}  # fmt: skip


def _deliverable(norm: str, modality: str, obj: str = "") -> str:
    """The thing to hand back. Media and code follow the modality; text takes the earliest named deliverable."""
    if modality == "image":
        return "logo" if contains(norm, "logo") else "image"
    if modality == "code" and obj in _CODE_DELIVERABLE:
        label = _CODE_DELIVERABLE[obj]
        return "DAX measure" if label == "measure" and contains(norm, "dax") else label
    if modality in _MEDIA_DELIVERABLE:
        return _MEDIA_DELIVERABLE[modality]
    best: tuple[int, int, str] = (10**9, 0, "response")
    for kws, label in DELIVERABLES:
        for k in kws:
            i = _find(norm, k)
            if 0 <= i and (i, -len(k)) < (best[0], best[1]):
                best = (i, -len(k), label)
    if best[2] == "code" and _SCRIPT_FOR_MEDIA.search(norm[best[0] : best[0] + 60]):
        return "video script"  # text to write, not a program
    return best[2]


def analyze(prompt: str, language_hint: str | None = None) -> Analysis:
    norm = normalize(prompt)
    words = _WORD.findall(norm)
    language = language_hint or detect_language(prompt)

    task = "other"
    for name, kws in TASK_KEYWORDS.items():  # dict order = precedence (fix > summarize > ... > create)
        if any(contains(norm, k) for k in kws):
            task = name
            break

    domain_scores = {d: sum(contains(norm, k) for k in kws) for d, kws in DOMAIN_KEYWORDS.items()}
    domains = [d for d, s in sorted(domain_scores.items(), key=lambda kv: -kv[1]) if s > 0]
    if "brand" in domains and "marketing" not in domains:
        domains.append("marketing")

    action, verb, obj = classify_action(prompt)
    modality = detect_modality(norm, action, verb, domains)
    wants_prompt = asks_for_prompt(prompt)
    deliverable = "prompt" if wants_prompt else _deliverable(norm, modality, obj)

    constraints: list[str] = []
    for pat in _CONSTRAINT_PATTERNS:
        for m in pat.finditer(prompt):
            c = m.group(0).strip(" .,;")
            if c and c.lower() not in (x.lower() for x in constraints):
                constraints.append(c)

    clauses = len(re.findall(r"[.;!?\n]|\band\b|\bthen\b|\bet\b|\bpuis\b|\bو", norm)) + 1
    if task == "plan" or len(words) > 120 or clauses > 6:
        complexity = "high"
    elif len(words) > 30 or clauses > 2 or len(domains) > 1:
        complexity = "medium"
    else:
        complexity = "low"

    return Analysis(
        language=language,
        task_type=task,
        domains=domains,
        deliverable=deliverable,
        complexity=complexity,
        constraints=constraints[:8],
        word_count=len(words),
        tokens=set(words),
        action=action,
        action_verb=verb,
        action_object=obj,
        blocking_inputs=blocking_inputs(prompt, action),
        modality=modality,
        wants_prompt=wants_prompt,
        user_structure=prompt.strip().count("\n") >= 2 or bool(_USER_SECTIONS.search(prompt)),
        tools=detect_tools(prompt),
    )
