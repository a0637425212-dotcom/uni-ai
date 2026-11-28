"""Regenerate the local-engine examples shown on the website (apps/web/src/lib/examples.ts).

Runs the real pipeline with the NullProvider (local engine, no AI call, Quick mode) and prints JSON.
Run from apps/api so the app package and the skills directory resolve:

    cd apps/api; $env:PYTHONPATH="."; uv run python ../../evaluations/website_examples.py

The AI-engine example on the site is not produced here; it is copied from a live A/B run (see examples.ts).
"""

import asyncio
import json
import sys

from app.config import get_settings
from app.engine import pipeline
from app.engine.providers import NullProvider
from app.engine.schemas import OptimizeRequest
from app.engine.skills import load_registry

CASES = [
    ("sql", "chatgpt", "Optimize this SQL query"),
    ("image", "nano_banana", "Product shot of a handmade ceramic mug on an oak table in morning light, for an online shop"),
    ("video", "kling", "A 6-second video of a red fox walking through snow at dusk, slow camera pan"),
    ("react", "claude", "Write a React component for a pricing table with three plans and a monthly/yearly toggle"),
    ("extension-dax", "chatgpt", "Write a DAX measure for monthly revenue growth in Power BI"),
]


async def main() -> None:
    registry = load_registry(get_settings().skills_dir)
    out = {}
    for key, platform, prompt in CASES:
        req = OptimizeRequest(prompt=prompt, mode="quick", platform=platform)
        res = (await pipeline.run(req, registry, NullProvider(), 2)).response.model_dump()
        out[key] = {
            "platform": platform,
            "request": prompt,
            "engine_mode": res["engine_mode"],
            "optimized": res["optimized"],
            "skills": [s["name"] for s in res["skills"]],
            "questions": res["clarifying_questions"],
        }
    json.dump(out, sys.stdout, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    asyncio.run(main())
