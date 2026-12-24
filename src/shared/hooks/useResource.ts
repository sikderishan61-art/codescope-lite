import { useCallback, useEffect, useRef, useState, type DependencyList } from "react";

export type ResourceState<T> =
  | { status: "loading" }
  | { status: "error"; error: unknown }
  | { status: "success"; data: T };

export type Resource<T> = ResourceState<T> & {
  reload: () => void;
  /** True while a reload is in flight and previous data is still shown. */
  refreshing: boolean;
};

/**
 * Load async data with cancellation. `reload()` refetches; stale data stays visible
 * (with `refreshing: true`) so lists don't flash back to skeletons during a refresh.
 */
export function useResource<T>(load: (signal: AbortSignal) => Promise<T>, deps: DependencyList): Resource<T> {
  const [state, setState] = useState<ResourceState<T>>({ status: "loading" });
  const [tick, setTick] = useState(0);
  const [refreshing, setRefreshing] = useState(false);
  const loadRef = useRef(load);
  loadRef.current = load;
  const lastTick = useRef(0);

  useEffect(() => {
    const controller = new AbortController();
    const isReload = tick !== lastTick.current;
    lastTick.current = tick;
    if (isReload) setRefreshing(true);
    else setState({ status: "loading" });
    loadRef
      .current(controller.signal)
      .then((data) => {
        if (controller.signal.aborted) return;
        setState({ status: "success", data });
        setRefreshing(false);
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        setState({ status: "error", error });
        setRefreshing(false);
      });
    return () => controller.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick]);

  const reload = useCallback(() => setTick((n) => n + 1), []);
  return { ...state, reload, refreshing };
}
