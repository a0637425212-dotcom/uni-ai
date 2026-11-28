import { useCallback, useEffect, useState } from "react";
import type { AuthState } from "./messages";
import { sendToBackground } from "./messages";

export function useAuth() {
  const [auth, setAuth] = useState<AuthState | null>(null);

  const refresh = useCallback(async () => {
    const res = await sendToBackground<AuthState>({ type: "auth:state" });
    if (res.ok) setAuth(res.data);
  }, []);

  useEffect(() => {
    void refresh();
    const onChange = (changes: Record<string, chrome.storage.StorageChange>, area: string) => {
      if (area === "local" && ("session" in changes || "settings" in changes)) void refresh();
    };
    chrome.storage.onChanged.addListener(onChange);
    return () => chrome.storage.onChanged.removeListener(onChange);
  }, [refresh]);

  return { auth, refresh };
}
