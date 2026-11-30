import React, { useEffect, useState } from "react";
import { api } from "../services/api";

const STATUS_STYLES = {
  pending:  { bg: "#eff6ff", color: "#1d4ed8", label: "Pending" },
  accepted: { bg: "#dcfce7", color: "#166534", label: "Joined ✓" },
  declined: { bg: "#f1f5f9", color: "#64748b", label: "Not going" },
};

export default function CleanupInvitations({ userId }) {
  const [notifs, setNotifs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [responding, setResponding] = useState(new Set());

  const load = async () => {
    setLoading(true);
    try {
      const data = await api.getNotifications(userId);
      setNotifs(data);
    } catch {
      // Silently fail — non-critical widget
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { if (userId) load(); }, [userId]);

  const respond = async (notifId, response) => {
    setResponding((prev) => new Set(prev).add(notifId));
    try {
      const updated = await api.respondNotification(notifId, response);
      setNotifs((prev) => prev.map((n) => n.id === notifId ? { ...n, status: updated.status } : n));
    } catch (e) {
      console.error("Notification response failed:", e);
    } finally {
      setResponding((prev) => { const s = new Set(prev); s.delete(notifId); return s; });
    }
  };

  if (loading) return null;
  if (!notifs.length) return null;

  return (
    <div style={{
      background: "#fffbeb", border: "1px solid #fde68a", borderRadius: 12,
      padding: "18px 20px", marginBottom: 20
    }}>
      <h3 style={{ margin: "0 0 14px", fontSize: 15, fontWeight: 700, color: "#92400e" }}>
        🧹 Cleanup Campaign Invitations
      </h3>
      <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
        {notifs.map((n) => {
          const st = STATUS_STYLES[n.status] || STATUS_STYLES.pending;
          const isPending = n.status === "pending";
          const isResponding = responding.has(n.id);
          return (
            <div key={n.id} style={{
              background: "#fff", borderRadius: 8, padding: "12px 16px",
              border: "1px solid #fde68a", display: "flex",
              justifyContent: "space-between", alignItems: "flex-start", gap: 12
            }}>
              <div style={{ flex: 1 }}>
                <div style={{ fontSize: 13, color: "#374151", marginBottom: 6 }}>
                  {n.message}
                </div>
                <div style={{ fontSize: 11, color: "#94a3b8" }}>
                  Campaign on {n.scheduled_date || "TBD"}
                  {n.utility_score ? ` · Relevance: ${(n.utility_score * 100).toFixed(0)}%` : ""}
                </div>
              </div>
              <div style={{ display: "flex", gap: 8, alignItems: "center", flexShrink: 0 }}>
                {isPending ? (
                  <>
                    <button
                      onClick={() => respond(n.id, "accepted")}
                      disabled={isResponding}
                      style={{
                        padding: "5px 12px", fontSize: 12, borderRadius: 6, cursor: "pointer",
                        background: "#16a34a", color: "#fff", border: "none", fontWeight: 600
                      }}
                    >
                      Join
                    </button>
                    <button
                      onClick={() => respond(n.id, "declined")}
                      disabled={isResponding}
                      style={{
                        padding: "5px 12px", fontSize: 12, borderRadius: 6, cursor: "pointer",
                        background: "#f1f5f9", color: "#475569", border: "1px solid #cbd5e1"
                      }}
                    >
                      Not now
                    </button>
                  </>
                ) : (
                  <span style={{
                    padding: "4px 10px", borderRadius: 12, fontSize: 11, fontWeight: 600,
                    background: st.bg, color: st.color
                  }}>
                    {st.label}
                  </span>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
