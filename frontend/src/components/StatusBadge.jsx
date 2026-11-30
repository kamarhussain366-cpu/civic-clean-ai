import React from "react";
import { Clock, CheckCircle2, RotateCw, AlertTriangle } from "lucide-react";

export default function StatusBadge({ status, size = "md" }) {
  const normalized = (status || "Pending").toLowerCase();

  let config = {
    bg: "bg-pending",
    label: "Pending",
    icon: Clock,
  };

  if (normalized.includes("progress")) {
    config = {
      bg: "bg-progress",
      label: "In Progress",
      icon: RotateCw,
    };
  } else if (normalized.includes("clean")) {
    config = {
      bg: "bg-cleaned",
      label: "Cleaned",
      icon: CheckCircle2,
    };
  }

  const Icon = config.icon;

  return (
    <span className={`status-pill ${config.bg} status-${size}`}>
      <Icon size={size === "sm" ? 12 : 14} className="status-icon" />
      <span>{config.label}</span>
    </span>
  );
}
