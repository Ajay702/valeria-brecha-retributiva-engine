import { useState } from "react";
import type { Demo } from "@/types";
import { eur, pct } from "@/lib/utils";
import { Section } from "./common";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { cn } from "@/lib/utils";

export function Register({ demo }: { demo: Demo }) {
  const [measure, setMeasure] = useState<"annual" | "hourly">("hourly");
  const rows = demo.register.filter((r) => r.measure === measure && r.concept === "total");
  const ind = demo.indicators;
  const money = (x: number | null) => eur(x, measure === "annual" ? 0 : 2);
  return (
    <Section
      id="register"
      step="2 · The register"
      title={`Annual pay shows a ${Math.round(ind.annual_mean_gap ?? 0)}% gap. Per hour worked it is ${Math.round(ind.a_mean_gap ?? 0)}%.`}
      lead="Mean and median by sex for every group and pay concept, annual and per hour (art. 5.2 RD 902/2020). Groups with fewer than five women or five men are suppressed so no one's pay can be inferred."
    >
      <div className="mb-4 flex items-center justify-between">
        <Tabs value={measure} onValueChange={(v) => setMeasure(v as "annual" | "hourly")}>
          <TabsList>
            <TabsTrigger value="annual">Annual pay received</TabsTrigger>
            <TabsTrigger value="hourly">Per hour worked</TabsTrigger>
          </TabsList>
        </Tabs>
        <span className="text-sm text-muted">Total pay, all concepts. Gap = (men − women) / men.</span>
      </div>
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Equal-value group</TableHead>
            <TableHead className="text-right">Women</TableHead>
            <TableHead className="text-right">Men</TableHead>
            <TableHead className="text-right">Mean, women</TableHead>
            <TableHead className="text-right">Mean, men</TableHead>
            <TableHead className="text-right">Mean gap</TableHead>
            <TableHead className="text-right">Median gap</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {rows.map((r) => (
            <TableRow key={r.group} className={r.group === "All workers" ? "bg-paper font-medium" : ""}>
              <TableCell>{r.group}</TableCell>
              <TableCell className="num text-right">{r.women_n}</TableCell>
              <TableCell className="num text-right">{r.men_n}</TableCell>
              {r.suppressed ? (
                <TableCell colSpan={4} className="text-right text-sm text-muted">
                  Suppressed: fewer than 5 {r.women_n < 5 ? "women" : "men"}
                </TableCell>
              ) : (
                <>
                  <TableCell className="num text-right">{money(r.women_mean)}</TableCell>
                  <TableCell className="num text-right">{money(r.men_mean)}</TableCell>
                  <TableCell className={cn("num text-right", (r.mean_gap ?? 0) >= 5 && "font-medium text-flag")}>{pct(r.mean_gap)}</TableCell>
                  <TableCell className={cn("num text-right", (r.median_gap ?? 0) >= 5 && "font-medium text-flag")}>{pct(r.median_gap)}</TableCell>
                </>
              )}
            </TableRow>
          ))}
        </TableBody>
      </Table>

      <div className="mt-8 grid grid-cols-[1fr_1fr] gap-10">
        <div>
          <h3 className="font-medium">Indicators to report (art. 11.1), per hour</h3>
          <dl className="mt-3 grid grid-cols-[1fr_auto] gap-y-1.5 text-sm">
            <Ind k="a) Mean gap" v={pct(ind.a_mean_gap)} />
            <Ind k="b) Mean gap in supplements" v={pct(ind.b_mean_gap_supplements)} />
            <Ind k="c) Median gap" v={pct(ind.c_median_gap)} />
            <Ind k="d) Median gap in supplements" v={pct(ind.d_median_gap_supplements)} />
            <Ind
              k="e) Receive a night plus, women / men"
              v={(() => {
                const n = ind.e_share_receiving.find((x) => x.concept === "plus_nocturnidad");
                return `${pct(n?.women, 0)} / ${pct(n?.men, 0)}`;
              })()}
            />
            <Ind k="g) By group" v="table above" />
          </dl>
        </div>
        <div>
          <h3 className="font-medium">f) Women and men in each pay quartile</h3>
          <div className="mt-3 grid gap-2">
            {ind.f_quartiles.map((q) => (
              <div key={q.quartile} className="grid grid-cols-[170px_1fr] items-center gap-3 text-[13px]">
                <span className="num whitespace-nowrap text-muted">Q{q.quartile} · {eur(q.min_hourly)}–{eur(q.max_hourly)}</span>
                <div className="flex h-5 overflow-hidden rounded-[4px] border border-line text-[11.5px]">
                  <div className="flex items-center bg-accent pl-2 text-white" style={{ width: `${q.women_pct}%` }}>{pct(q.women_pct, 0)} women</div>
                  <div className="flex flex-1 items-center justify-end bg-paper pr-2 text-muted">{pct(q.men_pct, 0)} men</div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </Section>
  );
}

function Ind({ k, v }: { k: string; v: string }) {
  return (
    <>
      <dt className="text-muted">{k}</dt>
      <dd className="num text-right">{v}</dd>
    </>
  );
}
