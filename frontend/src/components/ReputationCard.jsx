import { useEffect, useState } from "react";
import { api } from "../services/api";

export default function ReputationCard({ userId }) {
  const [rep, setRep] = useState(null);
  const [board, setBoard] = useState([]);
  useEffect(() => {
    if (userId) api.getReputation(userId).then(setRep).catch(() => {});
    api.getLeaderboard(5).then(setBoard).catch(() => {});
  }, [userId]);
  const color = rep?.tier === "Trusted" ? "#059669" : rep?.tier === "Regular" ? "#d97706" : "#dc2626";
  return (
    <div style={{ border: "1px solid #e2e8f0", borderRadius: 10, padding: 14, marginBottom: 16 }}>
      <strong>Your Reputation</strong>
      {rep && (
        <p style={{ margin: "8px 0" }}>
          <span style={{ fontSize: 28, fontWeight: 700, color }}>{rep.score}</span> / 100 - {rep.tier}
          <br /><small>{rep.good_reports} valid, {rep.bad_reports} rejected, {rep.cleaned_reports} cleaned</small>
        </p>
      )}
      <strong>Top Citizens</strong>
      <ol style={{ margin: "6px 0 0 18px" }}>
        {board.map((b) => <li key={b.user_id}>{b.name} - {b.score} ({b.tier})</li>)}
      </ol>
    </div>
  );
}
