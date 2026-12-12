import type { ComponentType } from "react";

import { Link } from "../../app/router";
import { useAuth, type Capability } from "../../contexts/AuthContext";
import { AccountSettings } from "./AccountSettings";
import { AuditLogSettings } from "./AuditLogSettings";
import { BillingSettings } from "./BillingSettings";
import { BrandsSettings } from "./BrandsSettings";
import { CompanySettings } from "./CompanySettings";
import { ModelStatusCard } from "../create/ModelStatusCard";
import { LinkedInSettings } from "./LinkedInSettings";
import { TeamSettings } from "./TeamSettings";
import { UsageSettings } from "./UsageSettings";

const TABS: { id: string; label: string; capability?: Capability; component: ComponentType }[] = [
  { id: "company", label: "Company profile", component: CompanySettings },
  { id: "brands", label: "Brands", component: BrandsSettings },
  { id: "linkedin", label: "LinkedIn", component: LinkedInSettings },
  { id: "team", label: "Team", component: TeamSettings },
  { id: "models", label: "AI models", component: () => <ModelStatusCard /> },
  { id: "billing", label: "Plan & usage", component: BillingSettings },
  { id: "usage", label: "Usage by month", component: UsageSettings },
  { id: "audit", label: "Audit log", capability: "view_audit_log", component: AuditLogSettings },
  { id: "account", label: "My account", component: AccountSettings },
];

export function SettingsPage({ tab }: { tab?: string }) {
  const { can } = useAuth();
  const visible = TABS.filter((t) => !t.capability || can(t.capability));
  const current = visible.find((t) => t.id === tab) ?? visible[0];
  const Component = current.component;

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h1>{current.label}</h1>
        </div>
      </div>
      <div className="settings-layout">
        <nav className="settings-nav panel">
          {visible.map((t) => (
            <Link key={t.id} to={`/settings/${t.id}`} className={t.id === current.id ? "active" : ""}>
              {t.label}
            </Link>
          ))}
        </nav>
        <section className="settings-body">
          <Component />
        </section>
      </div>
    </div>
  );
}

export default SettingsPage;
