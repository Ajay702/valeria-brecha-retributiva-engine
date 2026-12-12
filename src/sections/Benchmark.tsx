import type { Bench } from "@/types";
import { pct } from "@/lib/utils";
import { Section } from "./common";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { cn } from "@/lib/utils";

const ORDER = ["naive_monthly", "raw_hourly", "engine", "engine_strict"] as const;
const p100 = (x: number, d = 1) => `${(x * 100).toFixed(d)}%`;

export function Benchmark({ bench }: { bench: Bench }) {
  const cov = bench.coverage;
  const conf = bench.confounded_false_flags.engine;
  const masked = bench.masked.engine_recall;
  const small = bench.misses.filter((m) => Math.min(m.n_men, m.n_women) < 10).length;
  const crossing = bench.misses.filter((m) => m.ci[0] < 5 && m.ci[1] > 5).length;
  return (
    <Section
      id="bench"
      step="5 · Measured"
      title={`Tested on ${bench.companies} synthetic companies with planted gaps`}
      lead={`100 to 700 workers each, 1 to 3 sites, 4 to 6 groups, planted unjustified gaps of 0 to 10% per group and confounders correlated with sex in random directions. ${bench.groups_tested.toLocaleString("en-GB")} groups tested, ${bench.positives} with an unjustified gap of 5% or more; ${bench.groups_suppressed} groups with fewer than five women or men are suppressed for every method.`}
    >
      <div className="grid grid-cols-[1.25fr_1fr] gap-10">
        <div>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Method</TableHead>
                <TableHead className="text-right">Precision</TableHead>
                <TableHead className="text-right">Recall</TableHead>
                <TableHead className="text-right">F1, 95% CI</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {ORDER.map((k) => {
                const m = bench.methods[k];
                const main = k === "engine";
                return (
                  <TableRow key={k} className={main ? "bg-accent-soft" : ""}>
                    <TableCell className={cn(main && "font-medium")}>{m.label}</TableCell>
                    <TableCell className="num text-right">{m.precision.toFixed(2)}</TableCell>
                    <TableCell className="num text-right">{m.recall.toFixed(2)}</TableCell>
                    <TableCell className="num whitespace-nowrap text-right">
                      <span className={cn(main && "font-medium")}>{m.f1.toFixed(2)}</span>{" "}
                      <span className="text-muted">{m.ci.f1[0].toFixed(2)}–{m.ci.f1[1].toFixed(2)}</span>
                    </TableCell>
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
          <dl className="mt-6 grid grid-cols-2 gap-x-8 gap-y-5 text-sm">
            <Stat k="Error of the unexplained estimate" v={`${bench.mae.toFixed(2)} pp`} n={`95% CI ${bench.mae_ci[0].toFixed(2)}–${bench.mae_ci[1].toFixed(2)}; raw hourly gap as an estimate: ${bench.mae_raw_hourly.toFixed(2)} pp`} />
            <Stat k="95% intervals that contain the truth" v={p100(cov.p)} n={`Wilson CI ${p100(cov.lo)}–${p100(cov.hi)}, ${cov.k} of ${cov.n}`} />
            <Stat k="Wrong flags where night, part-time or seniority mix drive a raw gap ≥ 5%" v={p100(conf[0])} n={`raw hourly method: 100% · CI ${p100(conf[1])}–${p100(conf[2])}, n = ${bench.confounded_false_flags.n}`} />
            <Stat k="Unjustified gaps hidden by composition that it finds" v={p100(masked[0])} n={`raw hourly method: 0% · CI ${p100(masked[1])}–${p100(masked[2])}, n = ${bench.masked.n}`} />
          </dl>
        </div>
        <div>
          <h3 className="font-medium">Estimated gap against the planted gap</h3>
          <Calibration bench={bench} />
        </div>
      </div>

      <h3 className="mt-12 font-medium">Where it gets it wrong</h3>
      <p className="mt-1 max-w-[760px] text-sm text-muted">
        {bench.misses.length} of {bench.groups_tested.toLocaleString("en-GB")} groups land on the wrong side of 5%. {small} of
        them have fewer than ten women or ten men, where the interval is wide; most others sit within a point of the
        threshold. The largest misses:
      </p>
      <Table className="mt-3">
        <TableHeader>
          <TableRow>
            <TableHead>Company · group</TableHead>
            <TableHead className="text-right">Women / men</TableHead>
            <TableHead className="text-right">Planted</TableHead>
            <TableHead className="text-right">Estimated, 95% CI</TableHead>
            <TableHead className="text-right">Raw hourly</TableHead>
            <TableHead>Error</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {bench.misses.slice(0, 5).map((m) => (
            <TableRow key={`${m.company}-${m.group}`}>
              <TableCell>#{m.company} · {m.group}</TableCell>
              <TableCell className="num text-right">{m.n_women} / {m.n_men}</TableCell>
              <TableCell className="num text-right">{pct(m.truth)}</TableCell>
              <TableCell className="num text-right">{pct(m.unexplained)} <span className="text-muted">({pct(m.ci[0])} to {pct(m.ci[1])})</span></TableCell>
              <TableCell className="num text-right">{pct(m.raw_hourly)}</TableCell>
              <TableCell className="text-sm text-flag">{m.unexplained >= 5 ? "wrong flag" : "missed"}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
      <p className="mt-3 text-[13px] text-muted">
        {crossing} of the {bench.misses.length} misses have an interval that crosses 5%, so the engine marks them “probably
        unjustified” or “review” rather than a firm call. Asking for the whole interval above 5% gives precision {bench.methods.engine_strict.precision.toFixed(2)} at
        recall {bench.methods.engine_strict.recall.toFixed(2)}.
      </p>
    </Section>
  );
}

function Stat({ k, v, n }: { k: string; v: string; n: string }) {
  return (
    <div>
      <dt className="text-muted">{k}</dt>
      <dd className="num mt-0.5 text-[20px] font-medium">{v}</dd>
      <dd className="text-[12.5px] text-muted">{n}</dd>
    </div>
  );
}

function Calibration({ bench }: { bench: Bench }) {
  const W = 440, H = 300, L = 40, R = 12, T = 12, B = 36;
  const xs = (v: number) => L + (v / 10) * (W - L - R);
  const ymin = -2, ymax = 11;
  const ys = (v: number) => T + ((ymax - v) / (ymax - ymin)) * (H - T - B);
  const c = bench.calibration;
  const line = (f: (d: (typeof c)[number]) => number) => c.map((d, i) => `${i ? "L" : "M"}${xs(d.planted)},${ys(f(d))}`).join(" ");
  const series = [
    { key: "truth", label: "Planted (truth)", d: line((d) => d.truth), cls: "stroke-[#9c998f]", dash: "4 4" },
    { key: "naive", label: "Excel register", d: line((d) => d.naive_monthly), cls: "stroke-[#c9c6bd]", dash: "" },
    { key: "raw", label: "Raw hourly", d: line((d) => d.raw_hourly), cls: "stroke-[#7d7a72]", dash: "" },
    { key: "engine", label: "This engine", d: line((d) => d.engine), cls: "stroke-accent", dash: "" },
  ];
  return (
    <div className="mt-3">
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label="Mean estimated gap by planted gap">
        {[0, 2, 4, 6, 8, 10].map((v) => (
          <g key={v}>
            <line x1={L} x2={W - R} y1={ys(v)} y2={ys(v)} className="stroke-line" />
            <text x={L - 8} y={ys(v) + 4} textAnchor="end" className="fill-muted text-[11px]">{v}%</text>
            <text x={xs(v)} y={H - B + 18} textAnchor="middle" className="fill-muted text-[11px]">{v}%</text>
          </g>
        ))}
        <line x1={L} x2={W - R} y1={ys(5)} y2={ys(5)} className="stroke-flag/50" strokeDasharray="3 3" />
        {series.map((s) => (
          <path key={s.key} d={s.d} fill="none" strokeWidth={s.key === "engine" ? 2.25 : 1.5} strokeDasharray={s.dash} className={s.cls} />
        ))}
        {c.map((d) => <circle key={d.planted} cx={xs(d.planted)} cy={ys(d.engine)} r={3} className="fill-accent" />)}
        <text x={(W + L) / 2} y={H - 4} textAnchor="middle" className="fill-muted text-[11px]">Planted unjustified gap (group mean)</text>
      </svg>
      <div className="mt-1 flex flex-wrap gap-x-5 gap-y-1 text-[12.5px] text-muted">
        {series.map((s) => (
          <span key={s.key} className="inline-flex items-center gap-1.5">
            <svg width="18" height="6"><line x1="0" x2="18" y1="3" y2="3" strokeWidth="2" strokeDasharray={s.dash} className={s.cls} /></svg>
            {s.label}
          </span>
        ))}
      </div>
      <p className="mt-2 text-[12.5px] text-muted">Averages hide the problem with the baselines: per group their error is {bench.mae_raw_hourly.toFixed(1)} pp (raw hourly), because confounders push gaps both ways.</p>
    </div>
  );
}
