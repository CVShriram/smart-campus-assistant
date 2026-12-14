import { useQuery } from '@tanstack/react-query';
import { apiClient } from '../../lib/apiClient';
import { useAuth } from '../auth/AuthContext';
import type { TeamSuggestion } from '../dashboard/dashboardTypes';

export function useTeamSuggest(targetId: string | null, targetType: string | null) {
  const { token } = useAuth();
  return useQuery<TeamSuggestion>({
    queryKey: ['team', targetType, targetId],
    queryFn: async () => {
      const params = new URLSearchParams();
      if (targetId) params.set('target_id', targetId);
      if (targetType) params.set('target_type', targetType);
      const qs = params.toString();
      return await apiClient<TeamSuggestion>(`/api/teams/suggest${qs ? `?${qs}` : ''}`, { token });
    },
    enabled: !!token && !!targetId,
    staleTime: 30000,
  });
}
