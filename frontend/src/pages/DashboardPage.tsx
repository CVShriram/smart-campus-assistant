import { useEffect, useMemo, useRef, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { AppShell } from '../layouts/AppShell';
import { ProfilePanel } from '../features/profile/ProfilePanel';
import { DeadlineList } from '../features/deadlines/DeadlineList';
import { CardList } from '../features/recommendations/CardList';
import { AssistantPanel } from '../features/assistant/AssistantPanel';
import { TeamDrawer } from '../features/team/TeamDrawer';
import { ColdStartBanner } from '../components/ColdStartBanner';
import { useDashboard, getUrgencyValue, getDeadlineDate } from '../features/dashboard/useDashboard';
import { useAuth } from '../features/auth/AuthContext';
import { useRegistrationMutations } from '../features/recommendations/useRegistrationMutations';
import { useToasts } from '../components/ToastContext';
import type { RankedItem } from '../features/dashboard/dashboardTypes';
import { ApiError, messageOf } from '../lib/errors';
import { apiClient } from '../lib/apiClient';

export function DashboardPage() {
  const { user, token, handleUnauthorized } = useAuth();
  const qc = useQueryClient();
  const { push } = useToasts();
  const dashboard = useDashboard();
  const { registerEvent, trackOpportunity } = useRegistrationMutations();
  const [coldStart, setColdStart] = useState(false);
  const [teamTarget, setTeamTarget] = useState<{ id: string; type: string; title: string } | null>(null);
  const prevScoresRef = useRef<Record<string, number>>({});
  const [deltas, setDeltas] = useState<Record<string, number>>({});

  // Cold start probe / banner.
  useEffect(() => {
    let done = false;
    const slow = setTimeout(() => { if (!done) setColdStart(true); }, 3000);
    (async () => {
      try {
        await apiClient('/health', { timeoutMs: 60000 });
      } catch {
        // ignore; dashboard query will show real error
      } finally {
        done = true;
        clearTimeout(slow);
        // keep banner visible briefly if it was shown, then hide
        setTimeout(() => setColdStart(false), 800);
      }
    })();
    return () => { done = true; clearTimeout(slow); };
  }, []);

  // Global 401 handling for dashboard errors.
  useEffect(() => {
    const err = dashboard.error;
    if (err instanceof ApiError && err.status === 401) handleUnauthorized();
  }, [dashboard.error, handleUnauthorized]);

  const deadlines = useMemo(() => {
    const items = [...(dashboard.data?.deadlines || [])];
    items.sort((a, b) => {
      const ua = getUrgencyValue(a); const ub = getUrgencyValue(b);
      if (ub !== ua) return ub - ua;
      const da = getDeadlineDate(a) ? new Date(getDeadlineDate(a) as string).getTime() : Number.MAX_SAFE_INTEGER;
      const db = getDeadlineDate(b) ? new Date(getDeadlineDate(b) as string).getTime() : Number.MAX_SAFE_INTEGER;
      return da - db;
    });
    return items;
  }, [dashboard.data?.deadlines]);

  const events = dashboard.data?.events || [];
  const opportunities = dashboard.data?.opportunities || [];

  // Compute score deltas when ranked items change.
  useEffect(() => {
    const all: RankedItem[] = [...events, ...opportunities];
    if (all.length === 0) return;
    const nextDeltas: Record<string, number> = {};
    let changed = false;
    for (const item of all) {
      if (typeof item.score !== 'number') continue;
      const prev = prevScoresRef.current[item.id];
      if (typeof prev === 'number') {
        const d = Math.round((item.score - prev) * 10) / 10;
        if (d !== 0) { nextDeltas[item.id] = d; changed = true; }
      }
    }
    if (changed) {
      setDeltas(nextDeltas);
      const t = setTimeout(() => setDeltas({}), 8000);
      // commit new baseline
      const snapshot: Record<string, number> = { ...prevScoresRef.current };
      for (const item of all) if (typeof item.score === 'number') snapshot[item.id] = item.score;
      prevScoresRef.current = snapshot;
      return () => clearTimeout(t);
    } else {
      // first load / no change: commit baseline
      const snapshot: Record<string, number> = { ...prevScoresRef.current };
      for (const item of all) if (typeof item.score === 'number') snapshot[item.id] = item.score;
      prevScoresRef.current = snapshot;
    }
  }, [events, opportunities]);

  async function onRegisterEvent(item: RankedItem) {
    try {
      await registerEvent.mutateAsync(item.id);
      push('success', 'Registered. Added to your deadlines.');
    } catch (err: unknown) {
      if (err instanceof ApiError && err.status === 401) { handleUnauthorized(); return; }
      push('error', messageOf(err, "Couldn't register. Try again."));
    }
  }

  async function onTrackOpportunity(item: RankedItem) {
    try {
      await trackOpportunity.mutateAsync(item.id);
      push('success', 'Tracked. Added to your deadlines.');
    } catch (err: unknown) {
      if (err instanceof ApiError && err.status === 401) { handleUnauthorized(); return; }
      push('error', messageOf(err, "Couldn't track this opportunity. Try again."));
    }
  }

  const profileSkills = (dashboard.data?.profile?.skills || dashboard.data?.user?.skills || user?.skills || []) as string[];
  const profileInterests = (dashboard.data?.profile?.interests || dashboard.data?.user?.interests || user?.interests || []) as string[];
  const profileName = dashboard.data?.profile?.name || dashboard.data?.user?.name || user?.name;

  return (
    <AppShell>
      <ColdStartBanner show={coldStart} />
      {dashboard.error && !(dashboard.error instanceof ApiError && dashboard.error.status === 401) && (
        <div className="banner banner-warn" role="status">
          Some data couldn't be loaded. Showing what is available.{' '}
          <button className="btn btn-ghost btn-sm" onClick={() => void qc.invalidateQueries({ queryKey: ['dashboard'] })}>Retry</button>
        </div>
      )}

      <div className="dashboard-grid">
        <div className="dashboard-left">
          <ProfilePanel name={profileName} skills={profileSkills} interests={profileInterests} loading={dashboard.isLoading && !dashboard.data} />
          <AssistantPanel />
        </div>

        <div className="dashboard-main">
          <DeadlineList
            items={deadlines}
            loading={dashboard.isLoading && !dashboard.data}
            error={dashboard.error && !dashboard.data ? "Couldn't load deadlines." : null}
            onRetry={() => void dashboard.refetch()}
          />

          <div className="two-col">
            <CardList
              title="Recommended events"
              subtitle="Ranked by your profile. Updates after you save skills."
              kind="event"
              items={events}
              loading={dashboard.isLoading && !dashboard.data}
              error={dashboard.error && !dashboard.data ? "Couldn't load events." : null}
              onRetry={() => void dashboard.refetch()}
              onPrimary={onRegisterEvent}
              onSecondary={(item) => setTeamTarget({ id: item.id, type: 'event', title: item.title })}
              primaryLoadingId={registerEvent.isPending ? (registerEvent.variables as string) : null}
              deltas={deltas}
              emptyMessage="No events match your profile yet. Add interests or skills to see better matches."
            />
            <CardList
              title="Opportunities for you"
              subtitle="Internships, competitions, scholarships, and projects."
              kind="opportunity"
              items={opportunities}
              loading={dashboard.isLoading && !dashboard.data}
              error={dashboard.error && !dashboard.data ? "Couldn't load opportunities." : null}
              onRetry={() => void dashboard.refetch()}
              onPrimary={onTrackOpportunity}
              onSecondary={(item) => setTeamTarget({ id: item.id, type: 'opportunity', title: item.title })}
              primaryLoadingId={trackOpportunity.isPending ? (trackOpportunity.variables as string) : null}
              deltas={deltas}
              emptyMessage="No opportunities to show yet. Update your profile to get matches."
            />
          </div>
        </div>
      </div>

      <TeamDrawer
        open={!!teamTarget}
        targetId={teamTarget?.id || null}
        targetType={teamTarget?.type || null}
        targetTitle={teamTarget?.title || null}
        onClose={() => setTeamTarget(null)}
      />
    </AppShell>
  );
}
