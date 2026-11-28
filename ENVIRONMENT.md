# UNI.AI — Environment Inventory

Checked 2026-11-25, before implementation starts, on the developer's machine (the project folder was empty and not a git repo yet). This lists the tools that were available to build UNI.AI; none of them is needed to install or run it.

## Requested skills: all installed

| Skill | Installed name | When it gets used |
|---|---|---|
| ui-ux-pro-max | `ui-ux-pro-max:ui-ux-pro-max` | UX decisions, palettes, font pairings, accessibility |
| design | `ui-ux-pro-max:design` | Visual direction, layouts |
| ui-styling | `ui-ux-pro-max:ui-styling` | Component styling, Tailwind/CSS |
| design-system | `ui-ux-pro-max:design-system` | Tokens, component library |
| design-taste-frontend | `design-taste-frontend` | Final visual polish and review |
| react-expert | `react-expert` | React/Next.js components, hooks, state |
| react-doctor | `react-doctor` | Rendering and performance diagnostics |
| fastapi-expert | `fastapi-expert` | Python API, Pydantic, async SQLAlchemy, JWT |
| fullstack-guardian | `fullstack-guardian` | End-to-end features with security at each layer |
| postgres-pro | `postgres-pro` | Schema, queries, indexes |
| neon-postgres-egress-optimizer | `neon-postgres-egress-optimizer` | Cutting Neon data transfer |
| neon-ai-gateway | `neon-ai-gateway:neon-ai-gateway` | AI model routing through Neon |
| page-transition-animation | `web-animation-skills:page-transition-animation` | Route transitions |
| 60fps-animation | `web-animation-skills:60fps-animation` | Animation performance |
| svg-animation | `web-animation-skills:svg-animation` | Logo and illustration motion |
| test-master | `test-master` | Unit, integration and E2E tests |

Related skills that may also help: `nextjs-developer`, `typescript-pro`, `neon:neon`, `neon-auth:neon-auth`, `secure-code-guardian`, `web-animation-skills:accessible-animation`, `web-animation-skills:micro-interaction`, `playwright-cli`.

Skills are loaded one phase at a time, not all at once.

## MCP servers and integrations

| Integration | Status | Notes |
|---|---|---|
| Figma (official MCP) | Available | Read designs, write to Figma, Code Connect |
| Figma (marketing plugin) | **Connected** (2026-11-25) | Starter plan, View seat, Code Layers on. Figma documents a low monthly cap on MCP tool calls for Starter/View seats, so calls are saved for key screens |
| Supabase | Available | Projects, SQL, migrations, edge functions |
| Neon | No MCP server | Use the Neon CLI plus the Neon skills |
| Built-in browser pane | Available | Dev-server preview and visual checks |
| Claude in Chrome | Available | The user's own Chrome |
| Langfuse docs | Available | LLM observability docs |
| open-design | **Failed to connect** (timeout) | Retry, or restart the MCP client |
| motionsites, Canva, Notion, Slack, HubSpot and others | Need sign-in | Not needed unless the spec calls for them |

## Limitations

- No UNI.AI spec has been provided yet. Implementation waits for the final prompt.
- `open-design` is unreachable this session. Figma is the main design tool for now, backed by the ui-ux-pro-max skills.
- Figma calls are capped on the Starter plan, so design exploration happens in code and with the skills first. Only the main screens and the design system get pushed to Figma.
- Neon has no MCP connector here, so database setup on Neon goes through its CLI.
