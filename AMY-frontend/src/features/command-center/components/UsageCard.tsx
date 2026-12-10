import { useEffect, useState } from "react";

import { Link } from "../../../app/router";
import { getUsage } from "../../../services/api/workspaces";
import type { UsageSummary } from "../../../types/account";

/** AI runs used this month against the plan limit. */
export function UsageCard({ refreshKey }: { refreshKey: number }) {
  const [usage, setUsage] = useState<UsageSummary | null>(null);

  useEffect(() => {
    let alive = true;
    getUsage()
      .then((u) => alive && setUsage(u))
      .catch(() => alive && setUsage(null));
    return () => {
      alive = false;
    };
  }, [refreshKey]);

  const runs = usage?.usage?.ai_runs;
  const ratio = runs?.limit ? Math.min(1, runs.used / runs.limit) : 0;

  return (
    <article className="tile tile-usage">
      <div className="tile-head">
        <h3>AI runs this month</h3>
      </div>
      <div className="big-number">{runs ? runs.used : "—"}</div>
      <div className="bar">
        <i className={ratio >= 0.9 ? "danger" : ""} style={{ width: `${ratio * 100}%` }} />
      </div>
      <small className="muted">
        {runs ? (runs.limit === null ? "Unlimited" : `of ${runs.limit}`) : ""}
        {usage ? ` on ${usage.plan.name}` : ""}
      </small>
      <Link to="/settings/billing" className="tile-link">
        Plan & usage →
      </Link>
    </article>
  );
}
