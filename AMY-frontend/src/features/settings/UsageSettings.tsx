import { useEffect, useState } from "react";

import { errorMessage, Loading, Notice } from "../../components/ui/Form";
import { useAuth } from "../../contexts/AuthContext";
import { getMonthlyUsage } from "../../services/api/team";
import type { MonthlyUsage } from "../../types/team";

export function formatDuration(seconds: number): string {
  if (seconds <= 0) return "—";
  if (seconds < 60) return `${seconds} s`;
  const minutes = Math.round(seconds / 60);
  return minutes < 60 ? `${minutes} min` : `${Math.floor(minutes / 60)} h ${minutes % 60} min`;
}

const monthLabel = (period: string) =>
  new Date(`${period}-01T00:00:00Z`).toLocaleDateString([], { month: "short", year: "numeric", timeZone: "UTC" });

/** Posts, images, AI runs and GPU time per month (newest first). */
export function UsageSettings() {
  const { workspace } = useAuth();
  const [data, setData] = useState<MonthlyUsage | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    getMonthlyUsage(6)
      .then(setData)
      .catch((err) => setError(errorMessage(err)));
  }, [workspace?.id]);

  if (!data) return error ? <Notice kind="error">{error}</Notice> : <Loading />;
  const limit = data.limits.ai_runs;
  const months = [...data.months].reverse();

  return (
    <div className="panel card">
      <p className="muted">Usage per calendar month (UTC) on the {data.plan} plan.</p>
      <div className="table-scroll">
        <table className="table usage-table">
          <thead>
            <tr>
              <th>Month</th>
              <th>Posts written</th>
              <th>Images made</th>
              <th>AI runs{limit ? ` (of ${limit})` : ""}</th>
              <th>Scheduled</th>
              <th>GPU time (text)</th>
              <th>GPU time (images)</th>
            </tr>
          </thead>
          <tbody>
            {months.map((month) => (
              <tr key={month.period}>
                <td>{monthLabel(month.period)}</td>
                <td>{month.posts}</td>
                <td>{month.images}</td>
                <td>
                  {month.ai_runs}
                  {limit ? (
                    <span className="usage-meter" title={`${month.ai_runs} of ${limit} AI runs`}>
                      <i style={{ width: `${Math.min(100, (month.ai_runs / limit) * 100)}%` }} />
                    </span>
                  ) : null}
                </td>
                <td>{month.scheduled_posts}</td>
                <td>{formatDuration(month.gpu_text_seconds)}</td>
                <td>{formatDuration(month.gpu_image_seconds)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted small">{data.note}</p>
    </div>
  );
}
