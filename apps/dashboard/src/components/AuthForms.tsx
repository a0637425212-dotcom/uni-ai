"use client";

import { useEffect, useRef, useState } from "react";
import { Button } from "@uni/ui";
import { authAction, errorMessage, uni } from "@/lib/api";
import { Field, FormError } from "./AuthCard";

/** Only allow same-app relative redirects after sign-in. */
function safeNext(next: string | undefined) {
  return next && next.startsWith("/") && !next.startsWith("//") ? next : "/";
}

export function LoginForm({ next }: { next?: string }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  return (
    <form
      className="flex flex-col gap-4"
      onSubmit={async (e) => {
        e.preventDefault();
        const f = new FormData(e.currentTarget);
        setBusy(true);
        setError(null);
        try {
          await authAction("login", { email: f.get("email"), password: f.get("password") });
          window.location.href = safeNext(next);
        } catch (err) {
          setError(errorMessage(err));
          setBusy(false);
        }
      }}
    >
      <FormError message={error} />
      <Field label="Email" name="email" type="email" autoComplete="email" required />
      <Field label="Password" name="password" type="password" autoComplete="current-password" required />
      <Button type="submit" loading={busy} className="mt-2">
        Sign in
      </Button>
    </form>
  );
}

export function SignupForm() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [pwError, setPwError] = useState<string | null>(null);
  return (
    <form
      className="flex flex-col gap-4"
      onSubmit={async (e) => {
        e.preventDefault();
        const f = new FormData(e.currentTarget);
        const password = String(f.get("password") ?? "");
        if (password.length < 10) {
          setPwError("Use at least 10 characters.");
          return;
        }
        setPwError(null);
        setBusy(true);
        setError(null);
        try {
          await authAction("signup", { email: f.get("email"), password });
          window.location.href = "/?welcome=1";
        } catch (err) {
          setError(errorMessage(err));
          setBusy(false);
        }
      }}
    >
      <FormError message={error} />
      <Field label="Email" name="email" type="email" autoComplete="email" required />
      <Field
        label="Password"
        name="password"
        type="password"
        autoComplete="new-password"
        minLength={10}
        required
        hint="At least 10 characters, mixing letters with numbers or symbols."
        error={pwError}
      />
      <Button type="submit" loading={busy} className="mt-2">
        Create account
      </Button>
    </form>
  );
}

export function ForgotForm() {
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  if (done) return <p className="rounded-md border border-border p-4 text-[14px] text-fg">{done}</p>;
  return (
    <form
      className="flex flex-col gap-4"
      onSubmit={async (e) => {
        e.preventDefault();
        const f = new FormData(e.currentTarget);
        setBusy(true);
        setError(null);
        try {
          const r = await uni<{ message: string }>("auth/password/forgot", { method: "POST", body: { email: f.get("email") } });
          setDone(r.message);
        } catch (err) {
          setError(errorMessage(err));
        } finally {
          setBusy(false);
        }
      }}
    >
      <FormError message={error} />
      <Field label="Email" name="email" type="email" autoComplete="email" required />
      <Button type="submit" loading={busy}>
        Send reset link
      </Button>
    </form>
  );
}

export function ResetForm({ token }: { token: string }) {
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);
  const [error, setError] = useState<string | null>(null);
  if (!token) return <FormError message="This reset link is incomplete. Request a new one." />;
  if (done) {
    return (
      <div className="flex flex-col gap-4">
        <p className="rounded-md border border-success/30 bg-success/5 p-4 text-[14px] text-fg">
          Password changed. Every device was signed out, including the extension.
        </p>
        <a href="/login" className="text-[14px] text-accent hover:underline">
          Sign in with your new password
        </a>
      </div>
    );
  }
  return (
    <form
      className="flex flex-col gap-4"
      onSubmit={async (e) => {
        e.preventDefault();
        const f = new FormData(e.currentTarget);
        setBusy(true);
        setError(null);
        try {
          await uni("auth/password/reset", { method: "POST", body: { token, password: f.get("password") } });
          setDone(true);
        } catch (err) {
          setError(errorMessage(err));
        } finally {
          setBusy(false);
        }
      }}
    >
      <FormError message={error} />
      <Field label="New password" name="password" type="password" autoComplete="new-password" minLength={10} required hint="At least 10 characters, mixing letters with numbers or symbols." />
      <Button type="submit" loading={busy}>
        Set new password
      </Button>
    </form>
  );
}

export function VerifyEmail({ token }: { token: string }) {
  const [state, setState] = useState<{ kind: "working" } | { kind: "ok"; message: string } | { kind: "error"; message: string }>(
    token ? { kind: "working" } : { kind: "error", message: "This verification link is incomplete." },
  );
  const sent = useRef(false);
  useEffect(() => {
    if (!token || sent.current) return;
    sent.current = true; // single-use token: never submit twice (StrictMode double effects)
    uni<{ message: string }>("auth/verify-email", { method: "POST", body: { token } })
      .then((r) => setState({ kind: "ok", message: r.message }))
      .catch((err) => setState({ kind: "error", message: errorMessage(err) }));
  }, [token]);

  if (state.kind === "working") return <p className="text-[14px] text-fg-muted">Confirming your email…</p>;
  return (
    <div className="flex flex-col gap-4">
      {state.kind === "ok" ? (
        <p className="rounded-md border border-success/30 bg-success/5 p-4 text-[14px] text-fg">{state.message}</p>
      ) : (
        <FormError message={state.message} />
      )}
      <a href="/" className="text-[14px] text-accent hover:underline">
        Go to your dashboard
      </a>
    </div>
  );
}
