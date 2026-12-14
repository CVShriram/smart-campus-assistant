import { useState, useEffect } from 'react';
import { useProfileMutation } from './useProfileMutation';
import { useToasts } from '../../components/ToastContext';

type Props = {
  name?: string;
  skills: string[];
  interests: string[];
  loading?: boolean;
};

const SUGGESTED_SKILLS = ['Flutter', 'Python', 'React', 'Node.js', 'UI Design', 'Machine Learning'];

export function ProfilePanel({ name, skills, interests, loading }: Props) {
  const [draftSkills, setDraftSkills] = useState<string[]>(skills);
  const [draftInterests, setDraftInterests] = useState<string[]>(interests);
  const [newSkill, setNewSkill] = useState('');
  const [newInterest, setNewInterest] = useState('');
  const mutation = useProfileMutation();
  const { push } = useToasts();

  useEffect(() => { setDraftSkills(skills); }, [skills]);
  useEffect(() => { setDraftInterests(interests); }, [interests]);

  function addSkill(skill: string) {
    const s = skill.trim();
    if (!s) return;
    if (draftSkills.some((x) => x.toLowerCase() === s.toLowerCase())) return;
    setDraftSkills((prev) => [...prev, s]);
    setNewSkill('');
  }
  function removeSkill(skill: string) { setDraftSkills((prev) => prev.filter((s) => s !== skill)); }
  function addInterest(interest: string) {
    const s = interest.trim();
    if (!s) return;
    if (draftInterests.some((x) => x.toLowerCase() === s.toLowerCase())) return;
    setDraftInterests((prev) => [...prev, s]);
    setNewInterest('');
  }
  function removeInterest(interest: string) { setDraftInterests((prev) => prev.filter((s) => s !== interest)); }

  async function save() {
    try {
      await mutation.mutateAsync({ skills: draftSkills, interests: draftInterests });
      push('success', 'Profile updated — recommendations refreshed.');
    } catch (err: any) {
      push('error', err?.message || "Couldn't save profile. Try again.");
    }
  }

  const suggested = SUGGESTED_SKILLS.filter((s) => !draftSkills.some((d) => d.toLowerCase() === s.toLowerCase())).slice(0, 3);

  return (
    <section className="panel" aria-labelledby="profile-heading">
      <div className="panel-header">
        <div>
          <h2 id="profile-heading">Your profile</h2>
          <p className="panel-sub">{name || 'Student'}{skills.length ? '' : ' — add skills to get personalized picks.'}</p>
        </div>
      </div>
      {loading ? (
        <p className="muted">Loading profile…</p>
      ) : (
        <>
          <div style={{ marginBottom: 12 }}>
            <div className="small" style={{ fontWeight: 600, marginBottom: 6 }}>Skills</div>
            <div className="chip-row" aria-label="Your skills">
              {draftSkills.length === 0 && <span className="small muted">No skills yet.</span>}
              {draftSkills.map((s) => (
                <span key={s} className="chip chip-selected">
                  {s}
                  <button type="button" aria-label={`Remove ${s}`} onClick={() => removeSkill(s)}>×</button>
                </span>
              ))}
            </div>
            <div className="chip-row" aria-label="Suggested skills">
              {suggested.map((s) => (
                <button key={s} type="button" className="chip chip-add" onClick={() => addSkill(s)} aria-label={`Add ${s}`}>
                  + {s}
                </button>
              ))}
            </div>
            <div style={{ display: 'flex', gap: 8, marginTop: 8 }}>
              <input className="input" aria-label="Add a skill" placeholder="Add a skill" value={newSkill} onChange={(e) => setNewSkill(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); addSkill(newSkill); } }} />
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => addSkill(newSkill)}>Add</button>
            </div>
          </div>
          <div style={{ marginBottom: 14 }}>
            <div className="small" style={{ fontWeight: 600, marginBottom: 6 }}>Interests</div>
            <div className="chip-row" aria-label="Your interests">
              {draftInterests.length === 0 && <span className="small muted">No interests yet.</span>}
              {draftInterests.map((s) => (
                <span key={s} className="chip chip-selected">
                  {s}
                  <button type="button" aria-label={`Remove ${s}`} onClick={() => removeInterest(s)}>×</button>
                </span>
              ))}
            </div>
            <div style={{ display: 'flex', gap: 8, marginTop: 8 }}>
              <input className="input" aria-label="Add an interest" placeholder="Add an interest" value={newInterest} onChange={(e) => setNewInterest(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); addInterest(newInterest); } }} />
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => addInterest(newInterest)}>Add</button>
            </div>
          </div>
          <button type="button" className="btn btn-primary" onClick={save} disabled={mutation.isPending}>
            {mutation.isPending ? 'Saving…' : 'Save changes'}
          </button>
        </>
      )}
    </section>
  );
}
