import { useEffect, useState } from "react";
import { api } from "@/lib/api";

/** Pide ``path`` y vuelve a pedirlo cuando cambia cualquiera de ``deps``. */
export function useFetch<T>(path: string, deps: unknown[] = []) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    let alive = true;
    api
      .get<T>(path)
      .then((value) => alive && (setData(value), setError(null)))
      .catch((e: Error) => alive && setError(e.message));
    return () => {
      alive = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path, ...deps]);
  return { data, error };
}
