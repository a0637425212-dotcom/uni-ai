/**
 * Before/after examples for the website demo. Every one is a real engine output, copied verbatim.
 *
 * - "ai": the AI engine on NVIDIA's developer API, taken from the live A/B run
 *   evaluations/results/ab-2026-11-27T09-05-00Z-live/run.json (rows[].upgrade.optimized).
 * - "local": the local engine (no AI call), produced by `pipeline.run` with the NullProvider in Quick mode.
 *   Regenerate with: cd apps/api; $env:PYTHONPATH="."; uv run python ../../evaluations/website_examples.py
 *
 * If the engine changes, regenerate these rather than editing them by hand. Anything that is not a real
 * output must set engine "illustrative" so the page labels it that way.
 */

export type EngineKind = "ai" | "local" | "illustrative";

export interface DemoExample {
  id: string;
  tab: string;
  domain: string;
  target: { id: string; name: string; icon?: string; ink?: boolean };
  engine: EngineKind;
  engineLabel: string;
  source: string;
  request: string;
  upgraded: string;
  skills: string[];
  questions: string[];
  note?: string;
}

export const ENGINE_BADGE: Record<EngineKind, string> = {
  ai: "AI engine · NVIDIA",
  local: "Local engine · no AI call",
  illustrative: "Illustrative",
};

export const EXAMPLES: DemoExample[] = [
  {
    id: "dax",
    tab: "Power BI · DAX",
    domain: "Data & AI",
    target: { id: "chatgpt", name: "ChatGPT", icon: "/icons/openai.svg", ink: true },
    engine: "ai",
    engineLabel: "AI engine · NVIDIA nemotron-3.5-bolt-e4b · Quick",
    source: "Live A/B run, 27 Nov 2026, case d-en-dax-mom",
    request:
      "In my Power BI model, table Sales has Sales[OrderDate] and Sales[Amount]; a date table 'Date'[Date] is marked as a date table and related to Sales[OrderDate]; the measure [Total Sales] = SUM(Sales[Amount]) exists. Write a DAX measure for month-over-month revenue growth as a percentage.",
    upgraded:
      "Write the DAX measure for month-over-month revenue growth as a percentage within the Power BI model, utilizing the existing [Total Sales] measure which is defined as SUM(Sales[Amount]), and leveraging the established relationship between Sales[OrderDate] and the marked date table 'Date'[Date], ensuring the final code is presented entirely within a code block.",
    skills: ["Intent Analysis", "Output Formatting", "DAX Measures", "Power BI Semantic Modeling"],
    questions: [],
    note: "Every table, column and measure reference comes back exactly as written. The validator checks that.",
  },
  {
    id: "sql",
    tab: "SQL",
    domain: "Data & AI",
    target: { id: "chatgpt", name: "ChatGPT", icon: "/icons/openai.svg", ink: true },
    engine: "local",
    engineLabel: "Local engine · no AI call · Quick",
    source: "Local engine run, 27 Nov 2026",
    request: "Optimize this SQL query",
    upgraded:
      "Optimize this SQL query. Use only the tables and columns I give. If you need one I haven't given, use a clearly marked placeholder and list the placeholders after the query so I can replace them. Keep the results exactly the same, and say what makes it faster: the index it can use, filters on raw columns, fewer passes over large tables. Return the improved code, with a short note on what changed and why. Put the complete code in a code block.\n\n[paste the query here]\nIf the query is not above, ask me for it before you start. Don't guess it.",
    skills: ["Intent Analysis", "SQL"],
    questions: ["Paste the query you want worked on."],
    note: "Nothing was pasted, so the engine leaves a placeholder and asks for the query instead of guessing one.",
  },
  {
    id: "image",
    tab: "Image",
    domain: "Creative",
    target: { id: "nano_banana", name: "Nano Banana" },
    engine: "local",
    engineLabel: "Local engine · no AI call · Quick",
    source: "Local engine run, 27 Nov 2026",
    request: "Product shot of a handmade ceramic mug on an oak table in morning light, for an online shop",
    upgraded:
      "Product shot of a handmade ceramic mug on an oak table in morning light, for an online shop. Compose it around one clear focal point, with a deliberate camera angle and depth from foreground to background. Keep the palette restrained and tied to the mood, with one accent colour that draws the eye.",
    skills: ["Intent Analysis", "Output Formatting", "Image Generation"],
    questions: [],
    note: "For a media tool the prompt is the description itself. No \"create an image of\" wrapper.",
  },
  {
    id: "video",
    tab: "Video",
    domain: "Creative",
    target: { id: "kling", name: "Kling" },
    engine: "local",
    engineLabel: "Local engine · no AI call · Quick",
    source: "Local engine run, 27 Nov 2026",
    request: "A 6-second video of a red fox walking through snow at dusk, slow camera pan",
    upgraded:
      "A 6-second video of a red fox walking through snow at dusk, slow camera pan. Frame it as a close shot at the subject's height so the main action reads clearly. Give every movement real physical weight: liquids, fabric and hair move naturally, and nothing changes shape.",
    skills: ["Intent Analysis", "Video Generation"],
    questions: [],
    note: "The 6-second length the user set is kept. A changed duration counts as a hard validation issue.",
  },
  {
    id: "react",
    tab: "React",
    domain: "Development",
    target: { id: "claude", name: "Claude", icon: "/icons/claude.svg" },
    engine: "local",
    engineLabel: "Local engine · no AI call · Quick",
    source: "Local engine run, 27 Nov 2026",
    request: "Write a React component for a pricing table with three plans and a monthly/yearly toggle",
    upgraded:
      "Write a React component for a pricing table with three plans and a monthly/yearly toggle\n\n<instructions>\n- Cover the loading, empty, error and disabled states, not only the happy path.\n- Make it accessible: semantic HTML, full keyboard support and visible focus.\n</instructions>\n\n<output>\nGive the complete, runnable code and files, with brief setup and run steps. Put the complete code in an artifact.\n</output>",
    skills: ["Intent Analysis", "Task Decomposition", "Output Formatting", "Frontend Development"],
    questions: [],
    note: "Claude's target profile uses XML-style sections and asks for the code in an artifact.",
  },
];

/** The extension demo uses this real local-engine output (DAX request with no schema given). */
export const EXTENSION_EXAMPLE = {
  request: "Write a DAX measure for monthly revenue growth in Power BI",
  upgraded:
    "Write a DAX measure for monthly revenue growth in Power BI. Use only the table, column and measure names I give. If you need one I haven't given, use a clearly marked placeholder and list the placeholders after the code so I can replace them. Use DIVIDE for the ratio, so the measure returns blank instead of an error when the comparison value is zero or empty. Give the finished DAX measure, ready to use. Put the complete code in a code block.",
  skills: ["Intent Analysis", "DAX Measures", "Power BI Semantic Modeling"],
  engineLabel: "Local engine · no AI call",
};
