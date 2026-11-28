import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { getProvider } from "@uni/integrations";
import { Button, MonoLabel, StatusDot, Wordmark } from "@uni/ui";
import "../styles.css";
import type { PageInfo } from "../shared/messages";
import { pageInfo } from "../shared/tabs";
import { useAuth } from "../shared/useAuth";

function Popup() {
  const { auth } = useAuth();
  const [page, setPage] = useState<PageInfo | null | undefined>(undefined);

  useEffect(() => {
    void pageInfo().then(setPage);
  }, []);

  async function openPanel() {
    const win = await chrome.windows.getCurrent();
    if (win.id !== undefined) await chrome.sidePanel.open({ windowId: win.id });
    window.close();
  }

  const platformName = page?.platform ? getProvider(page.platform)?.name ?? page.platform : null;

  return (
    <div className="flex w-[300px] flex-col gap-4 p-4">
      <Wordmark />
      <div className="flex flex-col gap-2 rounded-md border border-border p-3">
        <div className="flex items-center gap-2 text-[13px]">
          <StatusDot tone={auth?.signedIn ? "success" : "neutral"} />
          <span className="text-fg">{auth?.signedIn ? auth.email : "Not connected to an account"}</span>
        </div>
        <div className="flex items-center gap-2 text-[13px]">
          <StatusDot tone={page?.platform ? (page.hasInput ? "success" : "warning") : "neutral"} />
          <span className="text-fg-muted">
            {page === undefined
              ? "Checking this tab…"
              : platformName
                ? page?.hasInput
                  ? `${platformName}: prompt box found`
                  : `${platformName}: prompt box not found yet`
                : "This site isn't supported for in-page optimization"}
          </span>
        </div>
      </div>
      <Button onClick={openPanel}>Open side panel</Button>
      <MonoLabel className="text-fg-subtle">
        {auth?.signedIn ? "Optimizations use your account settings" : "Works without an account · pair in the side panel"}
      </MonoLabel>
    </div>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <Popup />
  </StrictMode>,
);
