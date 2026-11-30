import React from "react";
import { ShieldAlert, ShieldCheck, AlertTriangle, Copy, Layers } from "lucide-react";

/**
 * FraudBadge displays the fraud score, decision, and explainable triggers
 * for Module 4 (Fraud & Duplicate Detection).
 */
export default function FraudBadge({
  score = 0,
  decision = "ACCEPT",
  flags = [],
  reporterCount = 1,
  mergedIntoReportId = null,
  size = "sm"
}) {
  // Only display 'Reported by N citizens' on the ORIGINAL root report, not child merged reports
  const isMerged = reporterCount && reporterCount > 1 && !mergedIntoReportId;

  let badgeClass = "badge-fraud-accept";
  let icon = <ShieldCheck size={size === "sm" ? 13 : 15} />;
  let label = "Accept";

  if (decision === "REVIEW") {
    badgeClass = "badge-fraud-review";
    icon = <AlertTriangle size={size === "sm" ? 13 : 15} />;
    label = `Review (${score} pts)`;
  } else if (decision === "REJECT") {
    badgeClass = "badge-fraud-reject";
    icon = <ShieldAlert size={size === "sm" ? 13 : 15} />;
    label = `Rejected (${score} pts)`;
  }

  // Parse flags if passed as string JSON
  let flagList = [];
  if (Array.isArray(flags)) {
    flagList = flags;
  } else if (typeof flags === "string") {
    try {
      flagList = JSON.parse(flags);
    } catch {
      flagList = [];
    }
  }

  return (
    <div className="flex flex-col gap-1">
      <div className="flex items-center gap-1.5 flex-wrap">
        <span className={`fraud-badge ${badgeClass} ${size === "sm" ? "text-xs px-2 py-0.5" : "text-sm px-2.5 py-1"}`}>
          {icon}
          <span>{label}</span>
        </span>

        {isMerged && (
          <span className="merged-citizens-tag" title="Multiple citizen confirmations merged into this issue">
            <Layers size={12} />
            <span>Reported by {reporterCount} citizens</span>
          </span>
        )}
      </div>

      {flagList.length > 0 && (
        <div className="fraud-flags-explain">
          {flagList.map((f, idx) => (
            <span key={idx} className="fraud-flag-chip" title={f.details || ""}>
              <strong>{f.trigger}</strong>
              {f.points > 0 ? ` (+${f.points} pts)` : ""}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}
