import type { Demo } from "@/types";
import { pct } from "@/lib/utils";
import { Call, Section, Verdict } from "./common";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { cn } from "@/lib/utils";

export function FiveTable({ demo, selected, onSelect }: { demo: Demo; selected: string; onSelect: (g: string) => void }) {
  const rows = demo.groups;
  const wrongA = rows.filter((r) => r.naive_monthly !== null && r.naive_flag !== r.truth >= 5).length;
  const wrongB = rows.filter((r) => r.raw_hourly !== null && r.raw_flag !== r.truth >= 5).length;
  const wrongE = rows.filter((r) => r.unexplained !== null && r.flagged !== r.truth >= 5).length;
  return (
    <Section
      id="five"
      step="3 · The 5% test"
      title="Same payroll, three answers to “which gaps must we fix?”"
      lead={
        <>
          The synthetic company has a known, planted unjustified gap in each group (last column), so every answer can be
          checked. The Excel register gets {wrongA} of {rows.length - 1} testable groups wrong, the raw hourly gap {wrongB},
          this engine {wrongE}. Click a group to see why.
        </>
      }
    >
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Group</TableHead>
            <TableHead className="text-right">Women / men</TableHead>
            <TableHead>Excel register, monthly gap</TableHead>
            <TableHead>Raw hourly gap</TableHead>
            <TableHead>Engine: unexplained gap, 95% CI</TableHead>
            <TableHead>Verdict</TableHead>
            <TableHead className="text-right">Planted</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {rows.map((r) => {
            const pos = r.truth >= 5;
            const active = r.group === selected;
            const testable = r.unexplained !== null;
            return (
              <TableRow
                key={r.group}
                onClick={() => testable && onSelect(r.group)}
                className={cn(testable && "cursor-pointer hover:bg-paper", active && "bg-accent-soft hover:bg-accent-soft")}
              >
                <TableCell>
                  <div className={cn("font-medium", active && "text-accent")}>{r.group}</div>
                  <div className="text-[12.5px] text-muted">{r.story}</div>
                </TableCell>
                <TableCell className="num whitespace-nowrap text-right">{r.n_women} / {r.n_men}</TableCell>
                <TableCell><Call value={pct(r.naive_monthly)} flagged={r.naive_flag} truthPositive={pos} suppressed={r.naive_monthly === null} /></TableCell>
                <TableCell><Call value={pct(r.raw_hourly)} flagged={r.raw_flag} truthPositive={pos} suppressed={r.raw_hourly === null} /></TableCell>
                <TableCell>
                  {testable ? (
                    <span className="inline-flex items-baseline gap-2 whitespace-nowrap">
                      <span className="num font-medium">{pct(r.unexplained)}</span>
                      <span className="num text-[12.5px] text-muted">{pct(r.ci![0])} to {pct(r.ci![1])}</span>
                    </span>
                  ) : (
                    <span className="text-muted">suppressed</span>
                  )}
                </TableCell>
                <TableCell><Verdict code={r.verdict} /></TableCell>
                <TableCell className="num text-right text-muted">{pct(r.truth)}</TableCell>
              </TableRow>
            );
          })}
        </TableBody>
      </Table>
      <p className="mt-3 text-[13px] text-muted">
        “flag” means the method says the group has an unjustified gap of 5% or more. Planted = the exact gap the generator put
        into women's personal plus, measured per hour. Any raw gap of 5% or more still needs a written justification by law; the
        verdict says whether it holds up.
      </p>
    </Section>
  );
}
