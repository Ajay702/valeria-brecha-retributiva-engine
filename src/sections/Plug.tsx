import { Section } from "./common";

export function Plug() {
  return (
    <Section id="plug" step="6 · In the product" title="How it would sit inside Valeria">
      <div className="grid grid-cols-2 gap-12 text-[15px]">
        <div>
          <h3 className="font-medium">Inputs Valeria already has</h3>
          <ul className="mt-3 grid gap-2 text-muted">
            <li>Payroll lines by concept: base, pagas, antigüedad, nocturnidad, festivos, horas extra, mejoras.</li>
            <li>Contracts with part-time share and fijo-discontinuo calls, altas and bajas.</li>
            <li>Shifts and time recording per month, with night and holiday hours.</li>
            <li>The convenio and level of each work centre, and the company's equal-value groups.</li>
          </ul>
          <h3 className="mt-6 font-medium">What it returns</h3>
          <ul className="mt-3 grid gap-2 text-muted">
            <li>The art. 5 register, annual and per hour, ready to export.</li>
            <li>The seven art. 11 indicators for the June 2027 report.</li>
            <li>A ranked list of groups to fix, with a Spanish justification draft for the rest.</li>
          </ul>
          <p className="mt-6 text-muted">
            The engine is one Python package with no dependencies. It can run nightly after payroll closes, so the register
            stays current instead of being rebuilt in Excel once a year.
          </p>
        </div>
        <div>
          <h3 className="font-medium">Limits</h3>
          <ul className="mt-3 grid gap-2 text-muted">
            <li>Measured on synthetic companies only. Real payrolls have messier records and factors the model lacks.</li>
            <li>Which jobs are of equal value is an input. Treating convenio level as lawful inside a group is a choice the company must defend.</li>
            <li>The interval width is calibrated on separate synthetic companies (×1.14 on the bootstrap SE); on real data it should be re-checked.</li>
            <li>Factor returns are shared across groups. A group that pays a plus at its own rate shows that difference as unexplained.</li>
            <li>Sick-leave supplements, dietas and pay in kind are not modelled. Not legal advice.</li>
          </ul>
        </div>
      </div>
    </Section>
  );
}
