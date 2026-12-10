"use client";

import { useCallback, useEffect, useRef } from "react";

/**
 * Tracks imperative AbortControllers and aborts all in-flight fetches on unmount.
 */
export function useAbortOnUnmount() {
  const controllersRef = useRef<Set<AbortController>>(new Set());

  useEffect(() => {
    const controllers = controllersRef.current;
    return () => {
      controllers.forEach((c) => c.abort());
      controllers.clear();
    };
  }, []);

  const withSignal = useCallback(
    async <T>(fn: (signal: AbortSignal) => Promise<T>): Promise<T> => {
      const controller = new AbortController();
      controllersRef.current.add(controller);
      try {
        return await fn(controller.signal);
      } finally {
        controllersRef.current.delete(controller);
      }
    },
    []
  );

  const abortAll = useCallback(() => {
    controllersRef.current.forEach((c) => c.abort());
    controllersRef.current.clear();
  }, []);

  return { withSignal, abortAll };
}
