"""Professional Tool Registry: the applications, languages, formats, databases and libraries a request can name.

Loaded from tools.json, separate from targets.json (the AI assistants and media tools a prompt goes to). The same
rule as targets: a capability, integration or constraint is a claim only when its basis is "page", with the
vendor source and the date it was read. A tool with no checked facts is in the registry for detection and
naming only ("the user works in SQLite"), never for claims about what it can do.

The engine uses it to name the tools a request mentions (Analysis.tools), so the compile step knows the user
works in DAX or SQLite. It does not connect to any tool.
"""

import json
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

TOOLS_FILE = Path(__file__).with_name("tools.json")
KINDS = frozenset({"application", "language", "format", "database", "library", "protocol"})
CLAIM_BASIS = frozenset({"page"})
_ARABIC = re.compile(r"[؀-ۿ]")


@dataclass(frozen=True)
class ToolFact:
    value: str | None
    basis: str
    source: str | None
    checked: str | None
    note: str = ""

    @property
    def claim(self) -> str | None:
        """The value, only when a vendor page states it; otherwise unknown."""
        return self.value if self.basis in CLAIM_BASIS else None


@dataclass(frozen=True)
class Tool:
    id: str
    name: str
    kind: str
    vendor: str | None
    aliases: tuple[str, ...]
    languages: tuple[str, ...] = ()
    formats: tuple[str, ...] = ()
    code_fence: str = ""
    capabilities: dict[str, ToolFact] = field(default_factory=dict)
    integrations: dict[str, ToolFact] = field(default_factory=dict)
    constraints: dict[str, ToolFact] = field(default_factory=dict)
    version_notes: str | None = None

    @property
    def documented(self) -> bool:
        return any(f.claim for group in (self.capabilities, self.integrations, self.constraints) for f in group.values())


class ToolRegistryError(ValueError):
    pass


def _facts(tid: str, group: str, raw: dict) -> dict[str, ToolFact]:
    out: dict[str, ToolFact] = {}
    for name, f in (raw or {}).items():
        fact = ToolFact(f.get("value"), f.get("basis", "unknown"), f.get("source"), f.get("checked"), f.get("note", ""))
        if fact.basis in CLAIM_BASIS and not (fact.value and fact.source and fact.checked):
            raise ToolRegistryError(f"{tid}.{group}.{name}: a page claim needs a value, a source and a checked date")
        out[name] = fact
    return out


@lru_cache(maxsize=1)
def load_tools(path: Path = TOOLS_FILE) -> dict[str, Tool]:
    raw = json.loads(path.read_text(encoding="utf-8"))["tools"]
    tools: dict[str, Tool] = {}
    for tid, t in raw.items():
        if t.get("kind") not in KINDS:
            raise ToolRegistryError(f"{tid}: kind must be one of {sorted(KINDS)}")
        aliases = tuple(a.strip().lower() for a in t.get("aliases", []) if a.strip())
        if not aliases:
            raise ToolRegistryError(f"{tid}: needs at least one alias")
        tools[tid] = Tool(
            id=tid,
            name=t["name"],
            kind=t["kind"],
            vendor=t.get("vendor"),
            aliases=aliases,
            languages=tuple(t.get("languages", [])),
            formats=tuple(t.get("formats", [])),
            code_fence=t.get("code_fence", ""),
            capabilities=_facts(tid, "capabilities", t.get("capabilities")),
            integrations=_facts(tid, "integrations", t.get("integrations")),
            constraints=_facts(tid, "constraints", t.get("constraints")),
            version_notes=t.get("version_notes"),
        )
    for tool in tools.values():
        for ref in tool.languages + tool.formats:
            if ref not in tools:
                raise ToolRegistryError(f"{tool.id}: unknown language or format {ref!r}")
    return tools


@lru_cache(maxsize=512)
def _alias_pattern(alias: str) -> re.Pattern[str]:
    body = r"\s+".join(re.escape(p) for p in alias.split())
    return re.compile(rf"(?<![\w-]){body}(?![\w-])")


def detect_tools(text: str) -> list[str]:
    """Ids of the tools a request names, in the order they first appear."""
    norm = re.sub(r"\s+", " ", (text or "").lower())
    found: list[tuple[int, str]] = []
    for tid, tool in load_tools().items():
        positions = []
        for alias in tool.aliases:
            if _ARABIC.search(alias):
                i = norm.find(alias)
            else:
                m = _alias_pattern(alias).search(norm)
                i = m.start() if m else -1
            if i >= 0:
                positions.append(i)
        if positions:
            found.append((min(positions), tid))
    return [tid for _i, tid in sorted(found)]


def tool_names(ids: list[str]) -> list[str]:
    tools = load_tools()
    return [tools[i].name for i in ids if i in tools]
