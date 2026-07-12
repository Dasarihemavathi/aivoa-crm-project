import { useSelector, useDispatch } from "react-redux";
import { updateField, resetForm, submitInteraction } from "../store/interactionsSlice";

const TYPES = ["Meeting", "Call", "Email", "Conference", "Sample Drop"];
const SENTIMENTS = ["positive", "neutral", "negative"];

export default function LogInteractionForm() {
  const dispatch = useDispatch();
  const { form, status } = useSelector((s) => s.interactions);
  const selectedHcpId = useSelector((s) => s.hcps.selectedHcpId);

  const set = (field) => (e) =>
    dispatch(updateField({ field, value: e.target.value }));

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!selectedHcpId) return;
    dispatch(submitInteraction({ hcpId: selectedHcpId, form }));
  };

  return (
    <div className="card">
      <div className="card-header">
        <span>Log HCP Interaction</span>
        <button type="button" className="btn btn-ghost" onClick={() => dispatch(resetForm())}>
          Clear
        </button>
      </div>
      <form className="card-body" onSubmit={handleSubmit}>
        <div className="field-row">
          <div className="field">
            <label htmlFor="interaction_type">Interaction Type</label>
            <select id="interaction_type" value={form.interaction_type} onChange={set("interaction_type")}>
              {TYPES.map((t) => (
                <option key={t} value={t}>{t}</option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor="attendees">Attendees</label>
            <input id="attendees" placeholder="Enter names or search…" value={form.attendees} onChange={set("attendees")} />
          </div>
        </div>

        <div className="field">
          <label htmlFor="topics_discussed">Topics Discussed</label>
          <textarea id="topics_discussed" placeholder="Enter key discussion points…" value={form.topics_discussed} onChange={set("topics_discussed")} />
        </div>

        <div className="field">
          <label>Observed / Inferred HCP Sentiment</label>
          <div className="sentiment-group">
            {SENTIMENTS.map((s) => (
              <div
                key={s}
                className={`sentiment-pill ${s} ${form.sentiment === s ? "active" : ""}`}
                onClick={() => dispatch(updateField({ field: "sentiment", value: s }))}
              >
                {s.charAt(0).toUpperCase() + s.slice(1)}
              </div>
            ))}
          </div>
        </div>

        <div className="field">
          <label htmlFor="outcomes">Outcomes</label>
          <textarea id="outcomes" placeholder="Key outcomes or agreements…" value={form.outcomes} onChange={set("outcomes")} />
        </div>

        <div className="field">
          <label htmlFor="follow_up_actions">Follow-up Actions</label>
          <textarea id="follow_up_actions" placeholder="Enter next steps or tasks…" value={form.follow_up_actions} onChange={set("follow_up_actions")} />
        </div>

        <button type="submit" className="btn btn-primary" disabled={status === "saving" || !selectedHcpId}>
          {status === "saving" ? "Saving…" : "Log Interaction"}
        </button>
      </form>
    </div>
  );
}
