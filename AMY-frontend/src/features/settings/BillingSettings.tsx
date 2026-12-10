import { useCallback, useEffect, useState } from "react";

import { useRouter } from "../../app/router";
import { errorMessage, Loading, Notice } from "../../components/ui/Form";
import { useAuth } from "../../contexts/AuthContext";
import { checkout, devSetPlan, getPlans, portal } from "../../services/api/billing";
import { getUsage } from "../../services/api/workspaces";
import type { Plan, PlansResponse, UsageMeter, UsageSummary } from "../../types/account";

function limitText(value: number | null): string {
  return value === null ? "Unlimited" : String(value);
}

function Meter({ label, meter }: { label: string; meter: UsageMeter }) {
  const ratio = meter.limit ? Math.min(1, meter.used / meter.limit) : 0;
  return (
    <div className="meter">
      <div className="meter-label">
        <span>{label}</span>
        <strong>
          {meter.used} / {limitText(meter.limit)}
        </strong>
      </div>
      <div className="meter-track">
        <div className={`meter-fill ${ratio >= 0.9 ? "danger" : ""}`} style={{ width: `${ratio * 100}%` }} />
      </div>
    </div>
  );
}

export function BillingSettings() {
  const { can, workspace, refresh } = useAuth();
  const { search } = useRouter();
  const [usage, setUsage] = useState<UsageSummary | null>(null);
  const [plans, setPlans] = useState<PlansResponse | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState("");
  const checkoutResult = search.get("checkout");

  const load = useCallback(async () => {
    try {
      const [u, p] = await Promise.all([getUsage(), getPlans()]);
      setUsage(u);
      setPlans(p);
    } catch (err) {
      setError(errorMessage(err));
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load, workspace?.id]);

  const choose = async (plan: Plan) => {
    setBusy(plan.key);
    setError("");
    try {
      if (plans?.billing_enabled) {
        const { url } = await checkout(plan.key);
        window.location.assign(url);
        return;
      }
      await devSetPlan(plan.key);
      await Promise.all([load(), refresh()]);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(null);
    }
  };

  const manage = async () => {
    setBusy("portal");
    try {
      window.location.assign((await portal()).url);
    } catch (err) {
      setError(errorMessage(err));
      setBusy(null);
    }
  };

  if (!usage || !plans) {
    return error ? <Notice kind="error">{error}</Notice> : <Loading />;
  }

  const canChange = can("manage_billing") && (plans.billing_enabled || plans.dev_plan_switch);

  return (
    <div className="stack">
      {checkoutResult === "success" && <Notice kind="success">Thank you! Your plan updates in a moment.</Notice>}
      {error && <Notice kind="error">{error}</Notice>}
      <div className="panel card">
        <h2>
          {usage.plan.name} plan <span className="muted small">· {usage.period}</span>
        </h2>
        <Meter label="AI runs this month" meter={usage.usage.ai_runs} />
        <Meter label="Scheduled posts this month" meter={usage.usage.scheduled_posts} />
        <Meter label="Team members" meter={usage.usage.members} />
        {plans.billing_enabled && can("manage_billing") && usage.plan.key !== "free" && (
          <button className="btn" type="button" onClick={() => void manage()} disabled={!!busy}>
            Manage subscription
          </button>
        )}
      </div>

      {!plans.billing_enabled && plans.dev_plan_switch && (
        <Notice>Development server: plans switch instantly without payment.</Notice>
      )}

      <div className="plan-grid">
        {plans.plans.map((plan) => (
          <div key={plan.key} className={`panel card plan-card ${plan.key === usage.plan.key ? "current" : ""}`}>
            <h3>{plan.name}</h3>
            <ul>
              <li>{limitText(plan.ai_runs_per_month)} AI runs / month</li>
              <li>{limitText(plan.members)} team members</li>
              <li>{limitText(plan.owned_workspaces)} company workspaces</li>
              <li>{limitText(plan.scheduled_posts)} scheduled posts / month</li>
              {plan.features.map((feature) => (
                <li key={feature}>{feature}</li>
              ))}
            </ul>
            {plan.key === usage.plan.key ? (
              <span className="badge badge-ok">Current plan</span>
            ) : (
              canChange &&
              (plan.key !== "free" || !plans.billing_enabled) && (
                <button className="btn btn-primary" type="button" onClick={() => void choose(plan)} disabled={!!busy}>
                  {busy === plan.key ? "…" : `Switch to ${plan.name}`}
                </button>
              )
            )}
          </div>
        ))}
      </div>
      {!can("manage_billing") && <p className="muted small">Only the workspace owner can change the plan.</p>}
    </div>
  );
}
