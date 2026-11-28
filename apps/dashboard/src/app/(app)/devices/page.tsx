"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Badge, Button, Panel, PanelHeader, Skeleton } from "@uni/ui";
import { ErrorNote, PageHeader } from "@/components/Shell";
import { uni, type Device } from "@/lib/api";

function Countdown({ until, onDone }: { until: number; onDone: () => void }) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, []);
  const left = Math.max(0, Math.round((until - now) / 1000));
  useEffect(() => {
    if (left === 0) onDone();
  }, [left, onDone]);
  return (
    <span className="font-mono">
      {Math.floor(left / 60)}:{String(left % 60).padStart(2, "0")}
    </span>
  );
}

export default function DevicesPage() {
  const qc = useQueryClient();
  const devices = useQuery({ queryKey: ["devices"], queryFn: () => uni<Device[]>("devices"), refetchInterval: 15_000 });
  const [code, setCode] = useState<{ code: string; until: number } | null>(null);

  const create = useMutation({
    mutationFn: () => uni<{ code: string; expires_in: number }>("devices/pair-code", { method: "POST", body: {} }),
    onSuccess: (r) => setCode({ code: r.code, until: Date.now() + r.expires_in * 1000 }),
  });
  const revoke = useMutation({
    mutationFn: (id: string) => uni(`devices/${id}`, { method: "DELETE" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["devices"] }),
  });

  return (
    <>
      <PageHeader title="Devices" description="Browsers and extensions signed in to your account. Revoking one signs it out at its next request." />

      <Panel className="mb-6">
        <PanelHeader title="Pair the Chrome extension" />
        <div className="flex flex-col gap-4 p-5">
          <ol className="list-decimal space-y-1 pl-5 text-[14px] text-fg-muted">
            <li>Create a one-time code here.</li>
            <li>In the extension, open the side panel, then Settings.</li>
            <li>Enter the code and click Pair. You never type your password into the extension.</li>
          </ol>
          {code ? (
            <div className="flex flex-col gap-2 rounded-md border border-accent/30 bg-accent/5 p-4 sm:flex-row sm:items-center sm:justify-between">
              <span className="font-mono text-[28px] tracking-[0.15em] text-fg" aria-live="polite">
                {code.code}
              </span>
              <span className="text-[13px] text-fg-muted">
                Expires in <Countdown until={code.until} onDone={() => setCode(null)} /> · works once
              </span>
            </div>
          ) : null}
          <Button className="self-start" variant={code ? "secondary" : "primary"} loading={create.isPending} onClick={() => create.mutate()}>
            {code ? "Create a new code" : "Create pairing code"}
          </Button>
          {create.isError ? <ErrorNote error={create.error} /> : null}
        </div>
      </Panel>

      <Panel>
        <PanelHeader title="Signed-in devices" meta={<span className="font-mono text-[12px] text-fg-subtle">{devices.data?.length ?? ""}</span>} />
        {devices.isError ? (
          <div className="p-4">
            <ErrorNote error={devices.error} />
          </div>
        ) : null}
        {devices.isLoading ? <Skeleton className="m-4 h-24" /> : null}
        <ul>
          {devices.data?.map((d) => (
            <li key={d.id} className="flex flex-col gap-2 border-b border-border px-4 py-3.5 last:border-0 sm:flex-row sm:items-center sm:justify-between">
              <div className="flex flex-col gap-0.5">
                <span className="flex items-center gap-2 text-[14px] text-fg">
                  {d.name}
                  {d.current ? <Badge tone="success">This browser</Badge> : null}
                  <Badge>{d.kind}</Badge>
                </span>
                <span className="text-[12px] text-fg-subtle">
                  Added {new Date(d.created_at).toLocaleDateString()} · last active {new Date(d.last_seen_at).toLocaleString()}
                </span>
              </div>
              {!d.current ? (
                <Button
                  size="sm"
                  variant="danger"
                  loading={revoke.isPending && revoke.variables === d.id}
                  onClick={() => {
                    if (confirm(`Sign out “${d.name}”?`)) revoke.mutate(d.id);
                  }}
                >
                  Revoke
                </Button>
              ) : null}
            </li>
          ))}
        </ul>
      </Panel>
    </>
  );
}
