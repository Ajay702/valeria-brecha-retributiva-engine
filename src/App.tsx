import { useState } from "react";
import { RotateCw } from "lucide-react";
import { useData } from "./useData";
import { Hero } from "./sections/Hero";
import { Hours } from "./sections/Hours";
import { Register } from "./sections/Register";
import { FiveTable } from "./sections/FiveTable";
import { Decomposition } from "./sections/Decomposition";
import { Benchmark } from "./sections/Benchmark";
import { Plug } from "./sections/Plug";
import { Button } from "@/components/ui/button";

export default function App() {
  const { state, reload } = useData();
  const [selected, setSelected] = useState("Sala y bar");

  return (
    <div className="mx-auto max-w-[1100px] px-8">
      <nav className="flex h-14 items-center justify-between border-b border-line text-sm">
        <span className="font-medium">Brecha retributiva engine</span>
        <span className="text-muted">Unofficial demo for Valeria, built from public information</span>
      </nav>

      {state.status === "loading" && (
        <div className="grid gap-4 py-16" aria-busy="true">
          <div className="h-10 w-3/4 animate-pulse rounded-md bg-paper" />
          <div className="h-5 w-2/3 animate-pulse rounded-md bg-paper" />
          <div className="h-64 animate-pulse rounded-lg bg-paper" />
          <p className="text-sm text-muted">Loading the register and benchmark results…</p>
        </div>
      )}

      {state.status === "error" && (
        <div className="my-16 rounded-lg border border-line bg-white p-6">
          <h2 className="font-medium">The results could not be loaded</h2>
          <p className="mt-1 text-sm text-muted">{state.message}</p>
          <p className="mt-1 text-sm text-muted">
            Regenerate them with <code className="num">npm run engine:demo</code> and <code className="num">npm run engine:bench</code>.
          </p>
          <Button variant="outline" className="mt-4" onClick={reload}><RotateCw /> Try again</Button>
        </div>
      )}

      {state.status === "ready" && (
        <main>
          <Hero demo={state.demo} bench={state.bench} />
          <Hours demo={state.demo} />
          <Register demo={state.demo} />
          <FiveTable demo={state.demo} selected={selected} onSelect={setSelected} />
          <Decomposition demo={state.demo} selected={selected} onSelect={setSelected} />
          <Benchmark bench={state.bench} />
          <Plug />
        </main>
      )}

      <footer className="border-t border-line py-8 text-[13px] text-muted">
        Unofficial demo, not affiliated with Valeria. Synthetic data generated from the public structure of hospitality
        convenios and the text of RDL 39/2026 (BOE-A-2026-24121). Not legal advice.
      </footer>
    </div>
  );
}
