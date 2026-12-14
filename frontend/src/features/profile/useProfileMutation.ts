import { useMutation, useQueryClient } from '@tanstack/react-query';
import { apiClient } from '../../lib/apiClient';
import { useAuth } from '../auth/AuthContext';
import type { User } from '../auth/authTypes';

/**
 * Persist profile edits through the real contract route.
 *
 * API_CONTRACTS.md: `PUT /api/me/profile` (bearer) accepts a partial body including
 * `skills: string[]` and `interests: string[]` and returns the updated user. The older
 * `/api/me/skills` + `PUT /api/me` guesses did not exist (405/404), so saving silently
 * failed in the UI.
 */
export function useProfileMutation() {
  const { token, refreshMe } = useAuth();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (payload: { skills: string[]; interests?: string[] }) => {
      return await apiClient<User>('/api/me/profile', { method: 'PUT', token, body: payload });
    },
    onSuccess: async () => {
      await refreshMe();
      await qc.invalidateQueries({ queryKey: ['dashboard'] });
      await qc.invalidateQueries({ queryKey: ['events'] });
      await qc.invalidateQueries({ queryKey: ['opportunities'] });
      await qc.invalidateQueries({ queryKey: ['deadlines'] });
    },
  });
}
