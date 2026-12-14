import { useMutation, useQueryClient } from '@tanstack/react-query';
import { apiClient } from '../../lib/apiClient';
import { useAuth } from '../auth/AuthContext';
import { ApiError } from '../../lib/errors';

export function useRegistrationMutations() {
  const { token } = useAuth();
  const qc = useQueryClient();

  const registerEvent = useMutation({
    mutationFn: async (eventId: string) => {
      try {
        return await apiClient<unknown>(`/api/events/${eventId}/register`, { method: 'POST', token, body: {} });
      } catch (err) {
        if (err instanceof ApiError && err.status === 409) return { already: true };
        throw err;
      }
    },
    onSuccess: async () => { await qc.invalidateQueries({ queryKey: ['dashboard'] }); },
  });

  const trackOpportunity = useMutation({
    mutationFn: async (opportunityId: string) => {
      try {
        return await apiClient<unknown>(`/api/opportunities/${opportunityId}/track`, { method: 'POST', token, body: {} });
      } catch (err) {
        if (err instanceof ApiError && err.status === 409) return { already: true };
        throw err;
      }
    },
    onSuccess: async () => { await qc.invalidateQueries({ queryKey: ['dashboard'] }); },
  });

  return { registerEvent, trackOpportunity };
}

