import { useQuery } from '@tanstack/react-query';
import { apiClient } from '../../lib/apiClient';
import { useAuth } from '../auth/AuthContext';
import type { DashboardData, DeadlineItem, RankedItem } from './dashboardTypes';
import { ApiError } from '../../lib/errors';

function asArray<T>(v: unknown): T[] { return Array.isArray(v) ? (v as T[]) : []; }

function normalizeDashboard(raw: unknown): DashboardData {
  const r = (raw && typeof raw === 'object' ? raw : {}) as Record<string, unknown>;
  // Support both aggregate shape and split shapes.
  const deadlines = asArray<DeadlineItem>(r.deadlines ?? (r as any).deadline_items);
  const events = asArray<RankedItem>(r.events ?? r.recommended_events);
  const opportunities = asArray<RankedItem>(r.opportunities ?? r.recommended_opportunities);
  const profile = (r.profile && typeof r.profile === 'object' ? r.profile : undefined) as DashboardData['profile'];
  const user = (r.user && typeof r.user === 'object' ? r.user : undefined) as DashboardData['user'];
  return { deadlines, events, opportunities, profile, user, meta: r.meta as DashboardData['meta'] };
}

export function useDashboard() {
  const { token, handleUnauthorized } = useAuth();
  return useQuery<DashboardData, ApiError>({
    queryKey: ['dashboard'],
    queryFn: async () => {
      // Prefer aggregate endpoint.
      try {
        const data = await apiClient<unknown>('/api/dashboard', { token });
        return normalizeDashboard(data);
      } catch (err) {
        // Fallback: compose split endpoints if aggregate not available.
        if (err instanceof ApiError && (err.status === 404 || err.status === 405)) {
          const [deadlines, events, opportunities, me] = await Promise.all([
            apiClient<unknown>('/api/deadlines', { token }).catch(() => []),
            apiClient<unknown>('/api/events', { token }).catch(() => []),
            apiClient<unknown>('/api/opportunities', { token }).catch(() => []),
            apiClient<unknown>('/api/me', { token }).catch(() => null),
          ]);
          return normalizeDashboard({ deadlines, events, opportunities, user: me, profile: me });
        }
        throw err;
      }
    },
    enabled: !!token,
    staleTime: 15000,
    retry: (count, err) => err.status !== 401 && count < 1,
    meta: { onUnauthorized: handleUnauthorized },
  });
}

export function getUrgencyValue(item: DeadlineItem): number {
  if (typeof item.urgency === 'number') return item.urgency;
  if (item.urgency && typeof item.urgency === 'object' && typeof item.urgency.value === 'number') return item.urgency.value;
  return 0;
}

export function getUrgencyComponents(item: DeadlineItem): { days_left?: number; type_weight?: number; load?: number } {
  if (item.urgency && typeof item.urgency === 'object' && item.urgency.components) return item.urgency.components;
  return {};
}

export function getDeadlineDate(item: DeadlineItem): string | null | undefined {
  return item.due_at || item.date;
}

export function getItemDate(item: RankedItem): string | null | undefined {
  return item.registration_deadline || item.deadline_at || item.starts_at || item.date;
}

export function isRegistered(item: RankedItem): boolean {
  return !!(item.is_registered || item.registered || item.status === 'registered' || item.status === 'tracked');
}

