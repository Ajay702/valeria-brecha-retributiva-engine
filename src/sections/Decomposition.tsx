import { useState } from "react";
import { Check, Copy } from "lucide-react";
import { motion } from "motion/react";
import type { Demo } from "@/types";
import { pct } from "@/lib/utils";
import { Section, Verdict } from "./common";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";

export function Decomposition({ demo, selected, onSelect }: { demo: Demo; selected: string; onSelect: (g: string) => void }) {
  const testable = demo.groups.filter((g) => g.unexplained !== null);
  const g = testable.find((x) => x.group === selected) ?? testable[0];
  const raw = (g.raw_hourly ?? 0);
  const factors = g.explained.filter((f) => Math.abs(f.pp) >= 0.05).sort((a, b) => Math.abs(b.pp) - Math.abs(a.pp));
  const values = [raw, g.unexplained!, g.ci![0], g.ci![1], 5, 0, ...factors.map((f) => f.pp)];
  const lo = Math.min(...values) - 1;
  const hi = Math.max(...values) + 1;
  const x = (v: number) => ((v - lo) / (hi - lo)) * 100;
  return (
    <Section
      id="why"
      step="4 · Explained and unexplained"
      title="Each gap split into lawful factors and the rest"
      lead="Pooled Oaxaca-Blinder decomposition of log hourly pay, men as the reference: seniority, night and holiday hours, overtime, contract type, convenio level and the work centre's provincial convenio. What is left is the unexplained gap, with a bootstrap 95% interval."
    >
      <Tabs value={g.group} onValueChange={onSelect}>
        <TabsList>
          {testable.map((t) => <TabsTrigger key={t.group} value={t.group}>{t.group}</TabsTrigger>)}
        </TabsList>
      </Tabs>
      <div className="mt-6 grid grid-cols-[1.15fr_1fr] gap-8">
        <Card className="p-5">
          <div className="mb-4 flex items-baseline justify-between">
            <span className="text-sm text-muted">Percentage points of men's hourly pay</span>
            <Verdict code={g.verdict} />
          </div>
          <div className="relative">
            <div className="pointer-events-none absolute inset-y-0 left-[130px] right-0">
              <div className="absolute inset-y-0 w-px bg-line" style={{ left: `${x(0)}%` }} />
              <div className="absolute inset-y-0 w-px border-l border-dashed border-flag/60" style={{ left: `${x(5)}%` }} />
            </div>
            <Bar label="Raw hourly gap" from={x(0)} to={x(raw)} value={raw} tone="ink" />
            {factors.map((f) => (
              <Bar key={f.factor} label={f.factor} from={x(0)} to={x(f.pp)} value={f.pp} tone="grey" />
            ))}
            <Bar label="Unexplained" from={x(0)} to={x(g.unexplained!)} value={g.unexplained!} tone={g.flagged ? "flag" : "accent"}
              ci={[x(g.ci![0]), x(g.ci![1])]} />
          </div>
          <div className="relative mt-2 ml-[130px] h-4 text-[12px] text-muted">
            <span className="absolute -translate-x-1/2" style={{ left: `${x(0)}%` }}>0</span>
            <span className="absolute -translate-x-1/2 text-flag" style={{ left: `${x(5)}%` }}>5%</span>
          </div>
          <p className="mt-4 text-sm text-muted">{g.verdict_text} Planted gap in this group: {pct(g.truth)}.</p>
        </Card>
        <Draft key={g.group} text={g.draft_es} />
      </div>
    </Section>
  );
}

function Bar({ label, from, to, value, tone, ci }: {
  label: string; from: number; to: number; value: number; tone: "ink" | "grey" | "accent" | "flag"; ci?: [number, number];
}) {
  const left = Math.min(from, to);
  const width = Math.abs(to - from);
  const color = { ink: "bg-ink", grey: "bg-[#b9b6ae]", accent: "bg-accent", flag: "bg-flag" }[tone];
  return (
    <div className="relative grid h-9 grid-cols-[130px_1fr] items-center">
      <span className={tone === "grey" ? "text-sm text-muted" : "text-sm font-medium"}>{label}</span>
      <div className="relative h-full">
        <motion.div
          className={`absolute top-1/2 h-3.5 -translate-y-1/2 rounded-[3px] ${color}`}
          initial={false}
          animate={{ left: `${left}%`, width: `${Math.max(width, 0.4)}%` }}
          transition={{ duration: 0.35, ease: "easeOut" }}
        />
        {ci && (
          <motion.div className="absolute top-1/2 h-px -translate-y-1/2 bg-ink" initial={false}
            animate={{ left: `${ci[0]}%`, width: `${ci[1] - ci[0]}%` }} transition={{ duration: 0.35 }}>
            <span className="absolute -top-1.5 left-0 h-3 w-px bg-ink" />
            <span className="absolute -top-1.5 right-0 h-3 w-px bg-ink" />
          </motion.div>
        )}
        <span className="num absolute top-1/2 -translate-y-1/2 pl-2 text-[12.5px]" style={{ left: `${Math.max(from, to)}%` }}>
          {value > 0 ? "+" : ""}{value.toFixed(1)}
        </span>
      </div>
    </div>
  );
}

function Draft({ text }: { text: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <div className="flex flex-col">
      <div className="mb-2 flex items-center justify-between">
        <h3 className="font-medium">Justification draft for the register</h3>
        <Button variant="outline" size="sm" onClick={() => {
          navigator.clipboard?.writeText(text).then(() => { setCopied(true); setTimeout(() => setCopied(false), 1500); }, () => {});
        }}>
          {copied ? <Check /> : <Copy />} {copied ? "Copied" : "Copy"}
        </Button>
      </div>
      <p lang="es" className="flex-1 rounded-lg border border-line bg-paper p-4 text-[14px] leading-relaxed">{text}</p>
      <p className="mt-2 text-[13px] text-muted">In Spanish, citing only factors the decomposition measured. A person reviews it before it is signed.</p>
    </div>
  );
}
