import { Wordmark } from "@uni/ui";

export function AuthCard({ title, subtitle, children, footer }: { title: string; subtitle?: React.ReactNode; children: React.ReactNode; footer?: React.ReactNode }) {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center px-4 py-16">
      <div
        className="uni-grid-bg pointer-events-none fixed inset-0 [mask-image:radial-gradient(60%_55%_at_50%_30%,#000,transparent_75%)]"
        aria-hidden
      />
      <div className="relative flex w-full max-w-[400px] flex-col gap-8">
        <a href="/" className="self-start" aria-label="UNI.AI dashboard">
          <Wordmark />
        </a>
        <div className="flex flex-col gap-2">
          <h1 className="uni-display text-[40px]">{title}</h1>
          {subtitle ? <p className="text-[14px] text-fg-muted">{subtitle}</p> : null}
        </div>
        {children}
        {footer ? <div className="text-[14px] text-fg-muted">{footer}</div> : null}
      </div>
    </main>
  );
}

export function Field({
  label,
  hint,
  error,
  ...input
}: React.InputHTMLAttributes<HTMLInputElement> & { label: string; hint?: string; error?: string | null }) {
  const id = input.id ?? input.name;
  return (
    <label htmlFor={id} className="flex flex-col gap-1.5">
      <span className="text-[13px] font-medium text-fg">{label}</span>
      <input id={id} className="field" aria-invalid={!!error} aria-describedby={error ? `${id}-err` : undefined} {...input} />
      {error ? (
        <span id={`${id}-err`} className="text-[12px] text-danger">
          {error}
        </span>
      ) : hint ? (
        <span className="text-[12px] text-fg-subtle">{hint}</span>
      ) : null}
    </label>
  );
}

export function FormError({ message }: { message: string | null }) {
  if (!message) return null;
  return (
    <p role="alert" className="rounded-md border border-danger/30 bg-danger/5 px-3 py-2.5 text-[13px] text-fg">
      {message}
    </p>
  );
}
