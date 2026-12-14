import { useMutation } from '@tanstack/react-query';
import { apiClient } from '../../lib/apiClient';
import { useAuth } from '../auth/AuthContext';
import type { AssistantResponse } from '../dashboard/dashboardTypes';

export function useAssistantAsk() {
  const { token } = useAuth();
  return useMutation<AssistantResponse, Error, string>({
    mutationFn: async (question: string) => {
      return await apiClient<AssistantResponse>('/api/assistant/ask', {
        method: 'POST',
        token,
        body: { question },
        timeoutMs: 12000,
      });
    },
  });
}
