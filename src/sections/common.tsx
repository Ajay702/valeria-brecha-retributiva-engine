import type { ReactNode } from "react";
import { cn } from "@/lib/utils";
import type { VerdictCode } from "@/types";

export function Section({ id, step, title, lead, children, className }: {
  id: string; step?: string; title: string; lead?: ReactNode; children: ReactNode; className?: string;
}) {
  return (
    <section id={id} className={cn("border-t border-line py-14", className)}>
      {step && <p className="mb-2 text-sm text-muted">{step}</p>}
      <h2 className="text-[26px] font-semibold leading-tight tracking-[-0.01em]">{title}</h2>
      {lead && <p className="mt-3 max-w-[760px] text-[15px] text-muted">{lead}</p>}
      <div className="mt-8">{children}</div>
    </section>
  );
}

export const VERDICT_LABEL: Record<VerdictCode, string> = {
  correct: "Must correct",
  likely: "Probably unjustified",
  review: "Review",
  justified: "Justified",
  ok: "No action",
  too_small: "Too small to test",
};

export function Verdict({ code }: { code: VerdictCode }) {
  const flag = code === "correct" || code === "likely";
  return (
    <span className={cn("inline-flex items-center gap-1.5 whitespace-nowrap text-sm", flag ? "font-medium text-flag" : code === "justified" ? "text-accent" : "text-muted")}>
      <span className={cn("size-1.5 rounded-full", flag ? "bg-flag" : code === "justified" ? "bg-accent" : "bg-line")} />
      {VERDICT_LABEL[code]}
    </span>
  );
}

/** A method's call on a group: flagged or not, and whether that matches the planted truth. */
export function Call({ value, flagged, truthPositive, suppressed }: {
  value: string; flagged: boolean; truthPositive: boolean; suppressed?: boolean;
}) {
  if (suppressed) return <span className="text-muted">suppressed</span>;
  const wrong = flagged !== truthPositive;
  return (
    <span className="inline-flex items-baseline gap-2 whitespace-nowrap">
      <span className="num">{value}</span>
      {flagged && <span className="text-[12px] font-medium text-flag">flag</span>}
      {wrong && (
        <span className="rounded-[4px] bg-flag-soft px-1.5 py-px text-[11.5px] text-flag">
          {flagged ? "wrong flag" : "missed"}
        </span>
      )}
    </span>
  );
}
