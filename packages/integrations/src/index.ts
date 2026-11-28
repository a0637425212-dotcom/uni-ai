/**
 * UNI Connect — provider capability registry.
 *
 * Describes what UNI.AI *actually* supports per provider today, not what a
 * provider might theoretically expose. Every capability carries a status:
 *
 *   - "supported"   implemented in this repo and covered by tests
 *   - "planned"     on the roadmap (TASKS.md), not implemented
 *   - "unavailable" the provider offers no authorized way to do this
 *
 * Rules (spec §34, §37):
 *   - Never mark billing/subscription sync "supported" without a verified,
 *     official API and an implementation in this repo.
 *   - Consumer subscriptions never imply API credits.
 *   - We never ask for account passwords or session cookies.
 */

export type CapabilityStatus = "supported" | "planned" | "unavailable";

export type ConnectionMethod =
  | "extension"
  | "api_key"
  | "oauth"
  | "mcp"
  | "manual";

export interface Capability {
  status: CapabilityStatus;
  note?: string;
}

export interface ProviderCapabilities {
  id: string;
  name: string;
  kind: "chat" | "api" | "media" | "aggregator";
  website: string;
  billingUrl?: string;
  methods: ConnectionMethod[];
  capabilities: {
    promptOptimizationInPage: Capability;
    observedBrowserActivity: Capability;
    apiUsageSync: Capability;
    subscriptionBillingSync: Capability;
    manualSubscriptionTracking: Capability;
  };
}

const NO_BILLING_API: Capability = {
  status: "unavailable",
  note: "No official API exposes consumer subscription billing. Track it manually.",
};
const MANUAL: Capability = { status: "supported", note: "Enter plan, price and renewal date yourself." };
const PLANNED_EXT: Capability = { status: "planned", note: "Extension adapter not built yet." };

export const providers: ProviderCapabilities[] = [
  {
    id: "chatgpt",
    name: "ChatGPT",
    kind: "chat",
    website: "https://chatgpt.com",
    billingUrl: "https://chatgpt.com/#settings/Subscription",
    methods: ["extension", "manual"],
    capabilities: {
      promptOptimizationInPage: { status: "supported" },
      observedBrowserActivity: { status: "planned", note: "Opt-in counting of optimizations only." },
      apiUsageSync: { status: "unavailable", note: "ChatGPT subscriptions are separate from OpenAI API billing." },
      subscriptionBillingSync: NO_BILLING_API,
      manualSubscriptionTracking: MANUAL,
    },
  },
  {
    id: "claude",
    name: "Claude",
    kind: "chat",
    website: "https://claude.ai",
    billingUrl: "https://claude.ai/settings/billing",
    methods: ["extension", "manual"],
    capabilities: {
      promptOptimizationInPage: { status: "supported" },
      observedBrowserActivity: { status: "planned", note: "Opt-in counting of optimizations only." },
      apiUsageSync: { status: "unavailable", note: "Claude plans are separate from Anthropic API billing." },
      subscriptionBillingSync: NO_BILLING_API,
      manualSubscriptionTracking: MANUAL,
    },
  },
  ...(
    [
      ["gemini", "Gemini", "https://gemini.google.com"],
      ["grok", "Grok", "https://grok.com"],
      ["perplexity", "Perplexity", "https://www.perplexity.ai"],
      ["deepseek", "DeepSeek", "https://chat.deepseek.com"],
      ["mistral", "Le Chat (Mistral)", "https://chat.mistral.ai"],
    ] as const
  ).map(
    ([id, name, website]): ProviderCapabilities => ({
      id,
      name,
      kind: "chat",
      website,
      methods: ["manual"],
      capabilities: {
        promptOptimizationInPage: PLANNED_EXT,
        observedBrowserActivity: { status: "planned" },
        apiUsageSync: { status: "planned", note: "Needs a verified usage endpoint first." },
        subscriptionBillingSync: NO_BILLING_API,
        manualSubscriptionTracking: MANUAL,
      },
    }),
  ),
  ...(
    [
      ["midjourney", "Midjourney", "https://www.midjourney.com", "media"],
      ["runway", "Runway", "https://runwayml.com", "media"],
      ["elevenlabs", "ElevenLabs", "https://elevenlabs.io", "media"],
      ["huggingface", "Hugging Face", "https://huggingface.co", "aggregator"],
    ] as const
  ).map(
    ([id, name, website, kind]): ProviderCapabilities => ({
      id,
      name,
      kind,
      website,
      methods: ["manual"],
      capabilities: {
        promptOptimizationInPage: { status: "unavailable", note: "No in-page integration planned yet." },
        observedBrowserActivity: { status: "unavailable" },
        apiUsageSync: { status: "planned", note: "Needs a verified usage endpoint first." },
        subscriptionBillingSync: NO_BILLING_API,
        manualSubscriptionTracking: MANUAL,
      },
    }),
  ),
  {
    id: "anthropic-api",
    name: "Anthropic API",
    kind: "api",
    website: "https://platform.claude.com",
    methods: ["api_key"],
    capabilities: {
      promptOptimizationInPage: { status: "unavailable" },
      observedBrowserActivity: { status: "unavailable" },
      apiUsageSync: {
        status: "planned",
        note: "Usage & Cost Analytics API requires an admin credential; not wired up yet.",
      },
      subscriptionBillingSync: { status: "unavailable" },
      manualSubscriptionTracking: MANUAL,
    },
  },
  {
    id: "openrouter",
    name: "OpenRouter",
    kind: "aggregator",
    website: "https://openrouter.ai",
    methods: ["api_key"],
    capabilities: {
      promptOptimizationInPage: { status: "unavailable" },
      observedBrowserActivity: { status: "unavailable" },
      apiUsageSync: { status: "planned" },
      subscriptionBillingSync: { status: "unavailable" },
      manualSubscriptionTracking: MANUAL,
    },
  },
];

export function getProvider(id: string): ProviderCapabilities | undefined {
  return providers.find((p) => p.id === id);
}

export function supports(id: string, cap: keyof ProviderCapabilities["capabilities"]): boolean {
  return getProvider(id)?.capabilities[cap].status === "supported";
}
