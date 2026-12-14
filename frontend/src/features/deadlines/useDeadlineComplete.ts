import { useMutation, useQueryClient } from '@tanstack/react-query';
import { apiClient } from '../../lib/apiClient';
import { useAuth } from '../auth/AuthContext';

type DeadlineResult = { id: string; status: string };

/** `PATCH /api/deadlines/{id}` is the contract's status transition (open -> done). */
export function useDeadlineComplete() {
  const { token } = useAuth();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) =>
      apiClient<DeadlineResult>(`/api/deadlines/${id}`, {
        method: 'PATCH',
        token,
        body: { status: 'done' },
      }),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ['dashboard'] });
      await qc.invalidateQueries({ queryKey: ['deadlines'] });
    },
  });
}
