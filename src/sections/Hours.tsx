import { useMemo, useState } from "react";
import type { Demo } from "@/types";
import { eur, num } from "@/lib/utils";
import { Section } from "./common";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Card } from "@/components/ui/card";

const FT = 1792;
const RATE = 14.4; // € per hour: base, seniority and personal plus of a camarero/a, pagas included

/** Same rule as engine/brecha/hours.py: contracted hours = active days x FT / 365 x part-time share. */
function simulate(parttime: number, season: string, joinMonth: number) {
  const year = 2026;
  const start = new Date(Date.UTC(year, joinMonth - 1, 1));
  let from = new Date(Date.UTC(year, 0, 1));
  let to = new Date(Date.UTC(year, 11, 31));
  if (season === "apr-oct") { from = new Date(Date.UTC(year, 3, 1)); to = new Date(Date.UTC(year, 9, 31)); }
  if (season === "jun-sep") { from = new Date(Date.UTC(year, 5, 1)); to = new Date(Date.UTC(year, 8, 30)); }
  if (start > from) from = start;
  const days = to >= from ? Math.round((to.getTime() - from.getTime()) / 86400000) + 1 : 0;
  const months = to >= from ? to.getUTCMonth() - from.getUTCMonth() + 1 : 0;
  const hours = (days * FT * parttime) / 365;
  const annual = hours * RATE;
  return { days, months, hours, annual, monthly: months ? annual / months : 0, hourly: hours ? RATE : 0 };
}

export function Hours({ demo }: { demo: Demo }) {
  const ex = demo.examples;
  return (
    <Section
      id="hours"
      step="1 · The denominator"
      title="Pay per hour worked, not per payslip"
      lead={
        <>
          The law asks for pay "por hora de trabajo". Four Camarero/a contracts from the demo company, same convenio
          table: the monthly payslip and the annual total swing with the contract; pay per hour worked stays in a narrow band.
          Hours come from time recording, or contracted hours where a month is missing ({demo.company.estimated_month_share}% of
          active months here).
        </>
      }
    >
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead className="w-[30%]">Worker</TableHead>
            <TableHead className="text-right">Days active</TableHead>
            <TableHead className="text-right">Avg payslip</TableHead>
            <TableHead className="text-right">Paid in {demo.company.year}</TableHead>
            <TableHead className="text-right">Hours worked</TableHead>
            <TableHead className="text-right">Per hour</TableHead>
            <TableHead className="text-right">Full-time equivalent</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {ex.map((e) => (
            <TableRow key={e.id}>
              <TableCell>
                <div className="font-medium">{e.label}</div>
                <div className="text-[13px] text-muted">{e.contract} · {e.level}</div>
              </TableCell>
              <TableCell className="num text-right">{e.active_days}</TableCell>
              <TableCell className="num text-right">{eur(e.monthly_avg, 0)}</TableCell>
              <TableCell className="num text-right">{eur(e.annual, 0)}</TableCell>
              <TableCell className="num text-right">{num(e.hours, 0)}</TableCell>
              <TableCell className="num text-right font-medium">{eur(e.hourly)}</TableCell>
              <TableCell className="num text-right">{eur(e.annual_fte, 0)}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
      <p className="mt-3 text-[13px] text-muted">
        Per-hour differences left after this are real pay differences: seniority, night and holiday pluses, the
        personal plus. The engine keeps them in the per-hour figure and explains them in step 4.
      </p>
      <Playground />
    </Section>
  );
}

function Playground() {
  const [pt, setPt] = useState(0.5);
  const [season, setSeason] = useState("full");
  const [join, setJoin] = useState(1);
  const r = useMemo(() => simulate(pt, season, join), [pt, season, join]);
  const full = useMemo(() => simulate(1, "full", 1), []);
  return (
    <Card className="mt-8 grid grid-cols-[1fr_1.4fr] gap-8 p-6">
      <div>
        <h3 className="font-medium">Try a contract</h3>
        <p className="mt-1 text-sm text-muted">Same hourly rate ({eur(RATE)}), {FT} full-time hours a year.</p>
        <div className="mt-4 grid gap-3 text-sm">
          <Field label="Working day">
            <select className="sel" value={pt} onChange={(e) => setPt(Number(e.target.value))}>
              <option value={1}>Full time</option>
              <option value={0.75}>75%</option>
              <option value={0.625}>62.5%</option>
              <option value={0.5}>50%</option>
            </select>
          </Field>
          <Field label="Active">
            <select className="sel" value={season} onChange={(e) => setSeason(e.target.value)}>
              <option value="full">All year</option>
              <option value="apr-oct">Fijo-discontinuo, Apr to Oct</option>
              <option value="jun-sep">Fijo-discontinuo, Jun to Sep</option>
            </select>
          </Field>
          <Field label="Joined in">
            <select className="sel" value={join} onChange={(e) => setJoin(Number(e.target.value))}>
              {["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"].map((m, i) => (
                <option key={m} value={i + 1}>{m} 2026</option>
              ))}
            </select>
          </Field>
        </div>
      </div>
      <div className="grid grid-cols-2 gap-x-8 gap-y-4 self-center">
        <Out label="Avg payslip" value={eur(r.monthly, 0)} vs={pctOf(r.monthly, full.monthly)} />
        <Out label="Paid in 2026" value={eur(r.annual, 0)} vs={pctOf(r.annual, full.annual)} />
        <Out label="Hours worked" value={num(r.hours, 0)} vs={`${r.days} active days`} />
        <Out label="Per hour worked" value={r.hours ? eur(r.hourly) : "no hours"} vs={r.hours ? "same as a full-timer" : "left out of hourly figures"} strong />
      </div>
    </Card>
  );
}

function pctOf(x: number, ref: number) {
  if (!ref) return "";
  const d = (x / ref - 1) * 100;
  return Math.abs(d) < 0.5 ? "same as a full-timer" : `${d > 0 ? "+" : ""}${d.toFixed(0)}% vs a full-timer`;
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="grid grid-cols-[100px_1fr] items-center gap-3">
      <span className="text-muted">{label}</span>
      {children}
    </label>
  );
}

function Out({ label, value, vs, strong }: { label: string; value: string; vs: string; strong?: boolean }) {
  return (
    <div>
      <div className="text-sm text-muted">{label}</div>
      <div className={strong ? "num text-[22px] font-medium text-accent" : "num text-[22px]"}>{value}</div>
      <div className="text-[13px] text-muted">{vs}</div>
    </div>
  );
}
