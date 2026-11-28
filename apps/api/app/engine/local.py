"""Local (no-AI) compiler.

Used when no AI provider is configured or the provider is unreachable. Same philosophy as the AI engine, done
deterministically: the user's own request stays word for word, and the routed skills' `defaults` add the
expert detail for dimensions the user left open (lighting, camera, tone, accessibility...). Nothing the user
said is changed, no fact is added, and skill instructions are never copied into the prompt.

Format follows formats.format_policy: prose for media, copy and fixes; sections only for multi-part builds,
plans and research. Responses are labelled engine_mode="local" so no one mistakes this for model output.
"""

import re

from app.engine import formats
from app.engine.adapters import headers_for, profile_for, section
from app.engine.architect import platform_capability
from app.engine.intent import Analysis, contains, normalize
from app.engine.router import RoutedSkill
from app.engine.schemas import ContextReport, Improvement, Intent

# The closing line keeps the user's primary action (intent.classify_action) and names the deliverable.
_ACTION_OUTPUT = {
    "en": {
        "execution": "Give the complete, runnable code and files, with brief setup and run steps.",
        "generation": "Give the finished {obj}, ready to use.",
        "design": "Give the finished design, ready to use.",
        "planning": "Give the plan itself: concrete steps, timing, and what each step needs.",
        "analysis": "Give the findings, conclusions and recommendations drawn from the information above.",
        "explanation": "",
        "debugging": "Give the cause of the problem and the fix: the corrected code or the exact change.",
        "transformation": "Return the {obj} itself.",
        "transformation_code": "Return the improved code, with a short note on what changed and why.",
    },
    "fr": {
        "execution": "Donne le code complet et exécutable avec ses fichiers, et les étapes d'installation et de lancement.",
        "generation": "Donne la version finale {obj}, prête à l'emploi.",
        "design": "Donne la version finale du design, prête à l'emploi.",
        "planning": "Donne le plan lui-même : étapes concrètes, calendrier et besoins de chaque étape.",
        "analysis": "Donne les constats, les conclusions et les recommandations tirés des informations ci-dessus.",
        "explanation": "",
        "debugging": "Donne la cause du problème et la correction : le code corrigé ou la modification exacte.",
        "transformation": "Rends directement la version transformée {obj}.",
        "transformation_code": "Rends le code amélioré, avec une courte note sur ce qui a changé et pourquoi.",
    },
}
_OBJ_DEFAULT = {"en": "text", "fr": "du texte"}
# Deliverable labels (intent.DELIVERABLES) as they read in the closing line.
_OBJ_LABEL = {
    "en": {"advertisement": "ad copy", "social media post": "post", "slogan options": "slogan options"},
    "fr": {
        "advertisement": "du texte publicitaire", "social media post": "du post", "email": "de l'e-mail",
        "article": "de l'article", "plan": "du plan", "slogan options": "des slogans", "video script": "du script vidéo",
        "report": "du rapport", "summary": "du résumé", "table": "du tableau", "prompt": "du prompt", "code": "du code",
        "DAX measure": "de la mesure DAX", "measure": "de la mesure", "SQL query": "de la requête SQL",
        "query": "de la requête", "calculated column": "de la colonne calculée", "data model": "du modèle de données",
    },
}  # fmt: skip
# Acronyms in an object noun, which intent keeps lowercased ("dax measure" reads "DAX measure").
_ACRONYMS = re.compile(r"\b(dax|sql|tmdl|pbip|kpi|api|ui|ux)\b")
# platform_capability sentences, in French.
_CAPABILITY_FR = {
    "Create the image itself.": "Crée l'image elle-même.",
    "Generate the video itself.": "Génère la vidéo elle-même.",
    "Generate the audio itself.": "Génère l'audio lui-même.",
    "Cite your sources.": "Cite tes sources.",
}
_CAPABILITY_FR_PREFIX = (
    ("Put the complete code in ", "Mets le code complet dans "),
    ("Build it as a working, responsive prototype in ", "Construis-le sous forme de prototype fonctionnel et responsive dans "),
    ("Give it as clean SVG code", "Donne-le en code SVG propre"),
    (
        "Give the layers, keyframe timings, easing curves and any expressions or code",
        "Donne les calques, les temps des images clés, les courbes d'accélération et les expressions ou le code",
    ),
)  # fmt: skip

_CONTEXT_HINTS: dict[str, list[str]] = {
    "audience": ["audience", "for ", "target", "customers", "clients", "cible", "pour ", "جمهور", "لـ"],
    "who it is for": ["for ", "audience", "pour ", "target"],
    "where it will run": [
        "instagram", "facebook", "tiktok", "linkedin", "google", "email", "website", "youtube", "print",
        "billboard", "site", "affiche", "flyer",
    ],
    "channel": ["instagram", "facebook", "tiktok", "linkedin", "google", "email", "website", "youtube"],
    "brand name": ['"', "“", "«", "called", "named", "appelée", "appelé", "nommée", "nommé"],
    "being sold": [
        "my ", "our ", "product", "service", "shop", "store", "app", "restaurant", "cafe", "café", "course", "brand",
        "mon ", "ma ", "notre ", "boutique", "produit", "منتج", "متجر", "ديال",
    ],
    "action the reader": ["sign up", "book", "buy", "order", "visit", "call", "download", "subscribe", "register", "cta"],
    "objective": ["awareness", "launch", "opening", "open ", "sales", "leads", "traffic", "installs", "sign-ups", "signups"],
    "timeline": ["next month", "next week", "tomorrow", "today", "deadline", "by ", "launch", "q1", "q2", "q3", "q4"],
    "budget": ["budget", "$", "€", "mad", "dh", "dirham"],
    "relevant code": ["```", "def ", "function", "class ", "const ", "import "],
    "exact error message": ["error:", "exception", "traceback", "erreur"],
    "framework": ["react", "vue", "svelte", "angular", "next", "nuxt", "astro", "solid", "html", "flutter", "swift",
                  "kotlin", "django", "flask", "fastapi", "laravel"],
    "data source": ["api", "json", "props", "mock", "database", "fetch", "endpoint", "données", "static"],
    "styling": ["css", "tailwind", "styled", "sass", "scss", "bootstrap", "mui", "shadcn", "chakra"],
    "language and runtime": ["python", "bash", "powershell", "node", "javascript", "excel", "google sheets", "sql"],
    "output format": ["csv", "json", "excel", "xlsx", "table", "file", "fichier"],
    "geography": ["in ", "à ", "en ", "في", "morocco", "maroc", "casablanca", "rabat", "france", "europe"],
    "research question": ["?", "effects", "impact", "whether", "how", "why", "what"],
    # Data skills (skills/data): names in brackets or a table(columns) list mean the schema is there.
    "table and column names": ["table", "column", "colonne", "schema", "schéma", "[", "(", "جدول"],
    "existing measures": ["["],
    "expected result": ["returns", "return ", "renvoie", "result", "résultat", "top ", " per ", " par ", " by "],
    "database and version": ["sqlite", "postgres", "mysql", "mariadb", "sql server", "t-sql", "bigquery", "snowflake",
                             "oracle", "duckdb", "redshift", "databricks"],
    "source tables": ["table", "source", "excel", "csv", "sql", "sharepoint", "dataverse", "fichier", "file"],
    "report questions": ["question", "kpi", "track", "suivre", "monitor", "show", "affiche"],
}  # fmt: skip
# A capitalised word inside a sentence is usually a name the user gave ("for Velo Rif", "à Essaouira").
_PROPER_NOUN = re.compile(r"(?<=[\w,;:’'] )[A-Z][\w’'-]+")

_QUESTIONS: dict[str, str] = {
    "what is being sold": "What exactly are you promoting?",
    "who it is for": "Who is it for?",
    "where it will run": "Where will it run?",
    "the one action the reader should take": "What should the reader do next?",
    "campaign objective": "What is the campaign's goal?",
    "target audience": "Who is the target audience?",
    "budget or scale": "What budget or scale are you working with?",
    "table and column names": "Which tables and columns does it use?",
    "existing measures": "Which existing measures should it build on?",
    "expected result": "What should the result show?",
    "database and version": "Which database, and which version, does it run on?",
    "source tables": "Which source tables or files feed the model?",
    "report questions": "Which questions must the report answer?",
}


def paste_question(blocking_input: str) -> str:
    """The question for a required input the user hasn't given ("the query" -> "Paste the query you want worked on.")."""
    return f"Paste {blocking_input} you want worked on."


def question_for(item: str) -> str:
    """A natural question for a missing-context item (falls back to 'What is the X?')."""
    if item in _QUESTIONS:
        return _QUESTIONS[item]
    clean = item.rstrip("?")
    return (
        f"{clean[:1].upper()}{clean[1:]}?"
        if clean.lower().startswith(("what", "who", "where", "when", "how", "which"))
        else f"What is the {clean}?"
    )


def missing_context(prompt: str, skills: list[RoutedSkill], limit: int = 4) -> list[str]:
    """Required-context items from domain skills that the prompt shows no sign of covering."""
    text = prompt.lower()
    has_name = bool(_PROPER_NOUN.search(prompt))
    out: list[str] = []
    for r in skills:
        if r.skill.meta.category == "core":
            continue
        for item in r.skill.meta.required_context:
            key = next((k for k in _CONTEXT_HINTS if k in item.lower()), None)
            covered = any(h in text for h in _CONTEXT_HINTS[key]) if key else False
            if key == "brand name" and has_name:
                covered = True
            if not covered and item not in out:
                out.append(item)
    return out[:limit]


def build_intent(prompt: str, analysis: Analysis, missing: list[str], target_model: str | None) -> Intent:
    first_line = re.split(r"(?<=[.!?])\s|\n", prompt.strip(), maxsplit=1)[0][:240]
    return Intent(
        primary_objective=first_line,
        secondary_objectives=[],
        domain=analysis.primary_domain,
        task_type=analysis.task_type,
        complexity=analysis.complexity,  # type: ignore[arg-type]
        expected_deliverable=analysis.deliverable,
        constraints=analysis.constraints,
        missing_information=missing,
        target_model=target_model,
        language=analysis.language,
    )


def enrichment(prompt: str, analysis: Analysis, skills: list[RoutedSkill], limit: int) -> tuple[list[str], list[str]]:
    """Expert sentences for the dimensions the user left open, from the routed skills' defaults.
    Returns (sentences, dimension names). Domain skills first, then core ones."""
    norm = normalize(prompt)
    lang = "fr" if analysis.language == "fr" else "en"
    sentences: list[str] = []
    dims: list[str] = []
    ordered = sorted(skills, key=lambda r: (r.skill.meta.category == "core", -r.score))
    for r in ordered:
        for d in r.skill.meta.defaults:
            if len(sentences) >= limit:
                return sentences, dims
            if d.modalities and analysis.modality not in d.modalities:
                continue
            if not d.modalities and analysis.modality in formats.MEDIA:
                continue  # copy and code defaults never apply to an image, a video or a voiceover
            if d.actions and analysis.action not in d.actions:
                continue
            if d.when_any and not any(contains(norm, k) for k in d.when_any):
                continue
            if d.dimension in dims or any(contains(norm, k) for k in d.covered_by):
                continue
            sentences.append(d.fr if lang == "fr" else d.en)
            dims.append(d.dimension)
    return sentences, dims


def _capability(analysis: Analysis, platform: str, lang: str) -> str:
    cap = platform_capability(analysis, platform)
    if lang != "fr" or not cap:
        return cap
    if cap in _CAPABILITY_FR:
        return _CAPABILITY_FR[cap]
    for en, fr in _CAPABILITY_FR_PREFIX:
        if cap.startswith(en):
            rest = cap[len(en) :]
            rest = rest.replace(", with the exact colours and typography.", ", avec les couleurs et la typographie exactes.")
            rest = rest.replace("a code block", "un bloc de code").replace("an artifact", "un artifact")
            return fr + rest.replace(" in ", " dans ")
    return cap


def _closing(analysis: Analysis, lang: str) -> str:
    if analysis.modality in formats.MEDIA and not analysis.wants_prompt:
        return ""  # the capability line ("Create the image itself.") closes a media prompt
    label = analysis.deliverable if analysis.deliverable != "response" else ""
    if lang == "fr":
        obj = _OBJ_LABEL["fr"].get(label, "")
    else:
        obj = _ACRONYMS.sub(lambda m: m.group(1).upper(), analysis.action_object) or _OBJ_LABEL["en"].get(label, label)
    key = analysis.action
    if key == "transformation" and analysis.modality == "code":
        key = "transformation_code"
    line = _ACTION_OUTPUT[lang][key]
    return line.format(obj=obj or _OBJ_DEFAULT[lang]) if line else ""


def _sentence(text: str) -> str:
    text = text.strip()
    if not text or text[-1] in ".!?…:»\"'”" or (text[-1] == ")" and text[-2:-1] in tuple(".!?")):
        return text
    return text + "."


def compile_local(
    prompt: str,
    analysis: Analysis,
    skills: list[RoutedSkill],
    mode: str,
    platform: str,
    custom_instructions: str | None,
) -> tuple[str, ContextReport, list[Improvement], list[str]]:
    lang = "fr" if analysis.language == "fr" else "en"
    policy = formats.format_policy(analysis, platform)
    missing = missing_context(prompt, skills)
    added, dims = enrichment(prompt, analysis, skills, 2 if mode == "quick" else 4)
    closing = _closing(analysis, lang)
    cap = _capability(analysis, platform, lang)
    blocked = analysis.blocking_inputs
    need = " and ".join(blocked) if lang == "en" else " et ".join(blocked)
    placeholder = f"[paste {need} here]" if lang == "en" else f"[colle {need} ici]"
    ask = ""
    if blocked:
        ask = (
            f"If {need} is not above, ask me for it before you start. Don't guess it."
            if lang == "en"
            else f"Si {need} n'est pas ci-dessus, demande-le-moi avant de commencer. Ne l'invente pas."
        )

    words = formats.spoken_words(prompt) if policy == formats.TARGET_SYNTAX else ""
    if words:
        # Text to speech reads every plain word aloud: hand back only the words the user quoted, unchanged.
        # Delivery tags need judgement about the line, so the local engine leaves them to the user.
        context = ContextReport(facts=[], assumptions=[], preferences=[], constraints=analysis.constraints, missing=[])
        fit = Improvement(
            category="model-fit",
            description=f"Kept only the words to be spoken, ready for {profile_for(platform).name} text to speech.",
        )
        return words, context, [fit], []

    if policy == formats.STRUCTURED:
        h = headers_for(analysis.language)
        style = profile_for(platform).section_style
        parts = [prompt.strip()]
        if custom_instructions:
            parts.append(section(style, "context", h["context"], custom_instructions.strip()))
        if added:
            parts.append(section(style, "instructions", h["instructions"], "\n".join(f"- {s}" for s in added)))
        if analysis.constraints:
            parts.append(section(style, "constraints", h["constraints"], "\n".join(f"- {c}" for c in analysis.constraints)))
        out = " ".join(x for x in (closing, cap) if x)
        if out:
            parts.append(section(style, "output", h["output"], out))
        if blocked:
            parts.append(section(style, "unknowns", h["unknowns"], f"{placeholder}\n{ask}"))
        optimized = "\n\n".join(parts)
    else:
        if analysis.action == "debugging":  # the cause and the fix come first, then how to check it
            body = " ".join([_sentence(prompt.strip()), closing, *added])
            closing = ""
        else:
            body = " ".join([_sentence(prompt.strip()), *added])
        tail = " ".join(x for x in (closing, cap) if x)
        paragraphs = [body + (" " + tail if tail else "")]
        if blocked:
            paragraphs.append(f"{placeholder}\n{ask}")
        if custom_instructions:
            paragraphs.append(custom_instructions.strip())
        optimized = "\n\n".join(paragraphs)

    improvements: list[Improvement] = []
    if dims:
        names = ", ".join(dims)
        improvements.append(Improvement(category="clarity", description=f"Added expert detail for what you left open: {names}."))
    if closing or cap:
        improvements.append(Improvement(category="deliverable", description="Named exactly what to hand back."))
    if cap:
        improvements.append(Improvement(category="model-fit", description=f"Fitted the request to {profile_for(platform).name}."))
    if blocked:
        improvements.append(Improvement(category="context", description="Marked where to paste what the task needs."))
    if not improvements:
        improvements.append(Improvement(category="clarity", description="Kept your request as written."))

    context = ContextReport(facts=[], assumptions=[], preferences=[], constraints=analysis.constraints, missing=missing)
    questions = [paste_question(b) for b in blocked]
    if mode != "quick":
        questions += [question_for(m) for m in missing[:3]]
    return optimized, context, improvements, questions[:3]
