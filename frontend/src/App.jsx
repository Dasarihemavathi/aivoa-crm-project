import { useEffect } from "react";
import { useSelector, useDispatch } from "react-redux";
import { fetchHcps, selectHcp } from "./store/hcpsSlice";
import LogInteractionForm from "./components/LogInteractionForm.jsx";
import ChatAssistant from "./components/ChatAssistant.jsx";

export default function App() {
  const dispatch = useDispatch();
  const { list, selectedHcpId, status } = useSelector((s) => s.hcps);

  useEffect(() => {
    dispatch(fetchHcps());
  }, [dispatch]);

  return (
    <div className="app-shell">
      <header className="app-header">
        <div className="brand">
          <span className="brand-mark">HC</span>
          HCP CRM — Log Interaction
        </div>
        <div className="hcp-selector">
          <label htmlFor="hcp-select" style={{ fontSize: 13, color: "var(--color-text-muted)" }}>
            HCP:
          </label>
          <select
            id="hcp-select"
            value={selectedHcpId || ""}
            onChange={(e) => dispatch(selectHcp(e.target.value))}
          >
            {status === "loading" && <option>Loading…</option>}
            {list.map((h) => (
              <option key={h.id} value={h.id}>
                {h.name} {h.specialty ? `— ${h.specialty}` : ""}
              </option>
            ))}
          </select>
        </div>
      </header>

      <main className="workspace">
        <LogInteractionForm />
        <ChatAssistant />
      </main>
    </div>
  );
}
