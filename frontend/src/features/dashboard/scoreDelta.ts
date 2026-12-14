import { useMemo, useRef } from 'react';
import type { RankedItem } from './dashboardTypes';

export function useScoreDeltas(items: RankedItem[]) {
  const prevRef = useRef<Record<string, number>>({});
  const deltas = useMemo(() => {
    const next: Record<string, number> = {};
    for (const item of items) {
      if (typeof item.score !== 'number') continue;
      const prev = prevRef.current[item.id];
      if (typeof prev === 'number') next[item.id] = Math.round((item.score - prev) * 10) / 10;
    }
    return next;
  }, [items]);

  // commit after render tick via timeout-like effect in caller; simpler: expose commit.
  const commit = () => {
    const snapshot: Record<string, number> = {};
    for (const item of items) {
      if (typeof item.score === 'number') snapshot[item.id] = item.score;
    }
    prevRef.current = snapshot;
  };

  return { deltas, commit };
}
