import React from "react";
import { CheckCircle2, AlertTriangle, Loader2, Sparkles, XCircle } from "lucide-react";

export function formatSeverity(severity) {
  if (!severity) return "Medium";
  const s = severity.toLowerCase().trim();
  if (s === "small_litter" || s === "small") return "Small Litter";
  if (s === "large_dump" || s === "large" || s === "critical") return "Large Dump";
  if (s === "not_garbage" || s === "clean") return "Not Garbage";
  return "Medium";
}

export function getSeverityClass(severity) {
  const formatted = formatSeverity(severity).toLowerCase().replace(" ", "_");
  if (formatted === "large_dump") return "severity-critical";
  if (formatted === "small_litter") return "severity-low";
  if (formatted === "not_garbage") return "severity-clean";
  return "severity-medium";
}

export default function VerificationBadge({ isVerified, confidence, isProcessing = false, size = "md" }) {
  if (isProcessing) {
    return (
      <span className={`verification-badge badge-processing badge-${size}`}>
        <Loader2 size={size === "sm" ? 12 : 14} className="spinner" />
        <span>Processing AI...</span>
      </span>
    );
  }

  if (isVerified === null || isVerified === undefined) {
    return (
      <span className={`verification-badge badge-pending badge-${size}`}>
        <Sparkles size={size === "sm" ? 12 : 14} />
        <span>Pending AI</span>
      </span>
    );
  }

  const confPercent = confidence !== null && confidence !== undefined
    ? Math.round(confidence * 100)
    : 94;

  if (isVerified) {
    return (
      <span className={`verification-badge badge-verified badge-${size}`}>
        <CheckCircle2 size={size === "sm" ? 13 : 15} className="text-emerald-600" />
        <span>Verified ({confPercent}%)</span>
      </span>
    );
  }

  return (
    <span className={`verification-badge badge-unverified badge-${size}`}>
      <XCircle size={size === "sm" ? 13 : 15} className="text-red-500" />
      <span>Unverified ({confPercent}%)</span>
    </span>
  );
}
