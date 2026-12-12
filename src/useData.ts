import { useCallback, useEffect, useState } from "react";
import type { Bench, Demo } from "./types";

type State =
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "ready"; demo: Demo; bench: Bench };

async function get<T>(path: string): Promise<T> {
  const res = await fetch(path);
  if (!res.ok) throw new Error(`${path}: HTTP ${res.status}`);
  return (await res.json()) as T;
}

export function useData() {
  const [state, setState] = useState<State>({ status: "loading" });
  const load = useCallback(() => {
    setState({ status: "loading" });
    Promise.all([get<Demo>("/data/demo.json"), get<Bench>("/data/bench.json")])
      .then(([demo, bench]) => setState({ status: "ready", demo, bench }))
      .catch((e: unknown) => setState({ status: "error", message: e instanceof Error ? e.message : String(e) }));
  }, []);
  useEffect(load, [load]);
  return { state, reload: load };
}
