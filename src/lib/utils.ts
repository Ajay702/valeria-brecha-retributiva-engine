import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

const nf = (d: number) => new Intl.NumberFormat("en-GB", { minimumFractionDigits: d, maximumFractionDigits: d });

export function pct(x: number | null | undefined, d = 1) {
  if (x === null || x === undefined) return "–";
  return `${nf(d).format(x)}%`;
}

export function eur(x: number | null | undefined, d = 2) {
  if (x === null || x === undefined) return "–";
  return `€${nf(d).format(x)}`;
}

export function num(x: number | null | undefined, d = 0) {
  if (x === null || x === undefined) return "–";
  return nf(d).format(x);
}
