import type { Bench, Demo } from "@/types";
import { pct } from "@/lib/utils";

export function Hero({ demo, bench }: { demo: Demo; bench: Bench }) {
  const e = bench.methods.engine;
  const a = bench.methods.naive_monthly;
  return (
    <header className="pb-14 pt-16">
      <h1 className="max-w-[860px] text-[40px] font-semibold leading-[1.12] tracking-[-0.02em]">
        A pay-gap register for RDL 39/2026 that tells you which 5% gaps you can defend
      </h1>
      <p className="mt-5 max-w-[760px] text-[17px] leading-relaxed text-muted">
        Since 19 November 2026 every employer must record pay by sex per hour worked, and justify any group whose
        gap is 5% or more. In hospitality the hours are the hard part: part-time contracts, fijos-discontinuos, people
        who join in August, night and holiday pluses. This engine builds the register from payroll and time-recording
        lines, then splits each gap into what lawful factors explain and what they don't.
      </p>
      <dl className="mt-10 grid max-w-[900px] grid-cols-3 gap-px overflow-hidden rounded-lg border border-line bg-line">
        <Fact term="Gap that needs a justification" value="5% or more" note="art. 28.3 ET" />
        <Fact term="Time to correct an unjustified gap" value="6 months" note="arts. 8.1.c and 11.6 RD 902/2020" />
        <Fact term="Companies with 150+ staff report" value="by 8 Jun 2027" note="DT 2ª, on 2026 payroll" />
      </dl>
      <p className="mt-8 text-[15px]">
        On {bench.companies} synthetic companies with planted gaps, it finds the unjustified ones with F1{" "}
        <span className="num font-medium">{e.f1.toFixed(2)}</span>. An Excel-style register built from monthly
        payslips gets <span className="num">{a.f1.toFixed(2)}</span>. Demo company below: {demo.company.name},{" "}
        {demo.company.workers.toLocaleString("en-GB")} workers, {demo.company.sites.length} sites, annual gap{" "}
        {pct(demo.indicators.annual_mean_gap)} but hourly gap {pct(demo.indicators.a_mean_gap)}.
      </p>
    </header>
  );
}

function Fact({ term, value, note }: { term: string; value: string; note: string }) {
  return (
    <div className="bg-white px-5 py-4">
      <dt className="text-sm text-muted">{term}</dt>
      <dd className="mt-1 text-[20px] font-semibold">{value}</dd>
      <dd className="text-[13px] text-muted">{note}</dd>
    </div>
  );
}
