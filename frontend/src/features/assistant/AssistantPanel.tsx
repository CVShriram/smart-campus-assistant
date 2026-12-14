import { useState } from 'react';
import { useAssistantAsk } from './useAssistantAsk';
import type { AssistantResponse } from '../dashboard/dashboardTypes';
import { formatDate } from '../../lib/format';

type Props = { onAnswer?: (answer: AssistantResponse) => void };

export function AssistantPanel({ onAnswer }: Props) {
  const [question, setQuestion] = useState('What should I focus on this week?');
  const [last, setLast] = useState<AssistantResponse | null>(null);
  const ask = useAssistantAsk();

  async function submit(e?: React.FormEvent) {
    e?.preventDefault();
    const q = question.trim();
    if (!q) return;
    try {
      const res = await ask.mutateAsync(q);
      setLast(res);
      onAnswer?.(res);
    } catch {
      // error rendered below
    }
  }

  const mode = last?.mode === 'fallback' ? 'fallback' : (last?.mode ? 'live' : null);

  return (
    <section className="panel" aria-labelledby="assistant-heading">
      <div className="panel-header">
        <div>
          <h2 id="assistant-heading">Campus Copilot</h2>
          <p className="panel-sub">Ask about your deadlines, events, or opportunities.</p>
        </div>
        {mode && (
          <span className={`mode-badge ${mode === 'fallback' ? 'mode-offline' : 'mode-live'}`}>
            <span className="mode-dot" aria-hidden="true"></span>
            {mode === 'fallback' ? 'Offline answer' : 'Live'}
          </span>
        )}
      </div>

      <form onSubmit={submit}>
        <label htmlFor="assistant-q" className="sr-only">Ask a question</label>
        <div className="assistant-input-row">
          <input id="assistant-q" className="input" value={question} onChange={(e) => setQuestion(e.target.value)} placeholder="What should I focus on this week?" maxLength={300} />
          <button type="submit" className="btn btn-primary" disabled={ask.isPending || !question.trim()}>
            {ask.isPending ? 'Thinking…' : 'Ask'}
          </button>
        </div>
      </form>

      {!last && !ask.isPending && !ask.isError && (
        <div>
          <p className="small muted">Suggested question:</p>
          <button type="button" className="suggested-q" onClick={() => setQuestion('What should I focus on this week?')}>
            "What should I focus on this week?"
          </button>
        </div>
      )}

      {ask.isPending && (
        <div className="assistant-answer" role="status" aria-live="polite">
          <p className="muted">Thinking…</p>
        </div>
      )}

      {ask.isError && !ask.isPending && (
        <div className="error-state" role="alert">
          <p>Couldn't get an answer. Try again.</p>
          <button className="btn btn-secondary btn-sm" onClick={() => void submit()}>Retry</button>
        </div>
      )}

      {last && !ask.isPending && (
        <div className="assistant-answer" aria-live="polite">
          <div className="answer-meta">
            <strong>{last.mode === 'fallback' ? 'Offline answer' : 'Answer'}</strong>
            {last.mode === 'fallback' && <span className="small muted">Based on your saved campus data.</span>}
          </div>
          <p className="answer-text">{last.answer_text || "I don't have that record in your campus data."}</p>
          {last.citations && last.citations.length > 0 && (
            <div className="citations" aria-label="Citations">
              {last.citations.map((c, i) => (
                <span key={`${c.id}-${i}`} className="citation-chip">
                  {c.name}{c.date ? ` — ${formatDate(c.date)}` : ''}
                </span>
              ))}
            </div>
          )}
          {last.cards && last.cards.length > 0 && (
            <div style={{ marginTop: 12, display: 'flex', flexDirection: 'column', gap: 8 }}>
              {last.cards.slice(0, 2).map((card) => (
                <div key={card.id} className="ranked-card" style={{ padding: 10 }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8 }}>
                    <div>
                      <div style={{ fontWeight: 600, fontSize: 13 }}>{card.title}</div>
                      <div className="small muted">{card.kind || card.type}{card.date ? ` · ${formatDate(card.date)}` : ''}</div>
                    </div>
                    {typeof card.score === 'number' && <span className="score-badge">score {Math.round(card.score)}</span>}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
