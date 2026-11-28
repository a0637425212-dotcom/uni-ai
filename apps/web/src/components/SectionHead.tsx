/** Section heading: mono index and eyebrow, serif title, lead. One pattern for every section. */
export function SectionHead({
  index,
  eyebrow,
  id,
  title,
  lead,
}: {
  index: string;
  eyebrow: string;
  id: string;
  title: string;
  lead?: string;
}) {
  return (
    <header className="sec-head">
      <p className="uni-eyebrow flex items-center gap-3">
        <span className="text-accent-soft">{index}</span>
        <span className="h-px w-8 bg-border-strong" aria-hidden />
        {eyebrow}
      </p>
      <div className="sec-head-row">
        <h2 id={id} className="h2">
          {title}
        </h2>
        {lead ? <p className="lead">{lead}</p> : null}
      </div>
    </header>
  );
}
