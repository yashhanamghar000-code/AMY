import { useCallback, useEffect, useRef, useState } from "react";

import { useAuth } from "../../contexts/AuthContext";
import { useCommandCenter } from "../../contexts/CommandCenterContext";
import { listNotifications, markAllNotificationsRead, markNotificationRead } from "../../services/api/planning";
import type { AppNotification } from "../../types/planning";
import { useRouter } from "../router";

function ago(seconds: number): string {
  const diff = Math.max(0, Date.now() / 1000 - seconds);
  if (diff < 60) return "just now";
  if (diff < 3600) return `${Math.floor(diff / 60)} min ago`;
  if (diff < 86400) return `${Math.floor(diff / 3600)} h ago`;
  return new Date(seconds * 1000).toLocaleDateString();
}

/** Bell with unread count; refreshes on live `notification.created` events. */
export function NotificationsBell() {
  const { workspace } = useAuth();
  const { subscribeEvents } = useCommandCenter();
  const { navigate, pathname } = useRouter();
  const [items, setItems] = useState<AppNotification[]>([]);
  const [unread, setUnread] = useState(0);
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  const enabled = !!workspace?.onboarding_completed;

  const load = useCallback(async () => {
    if (!enabled) return;
    try {
      const data = await listNotifications();
      setItems(data.items);
      setUnread(data.unread);
    } catch {
      // The bell is not critical: keep the last list.
    }
  }, [enabled]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(
    () =>
      subscribeEvents((event) => {
        if (event.type === "notification.created") void load();
      }),
    [subscribeEvents, load]
  );

  useEffect(() => {
    if (!open) return;
    const close = (event: MouseEvent) => {
      if (!box.current?.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, [open]);

  useEffect(() => setOpen(false), [pathname]);

  if (!enabled) return null;

  const openItem = async (item: AppNotification) => {
    if (!item.read) {
      setItems((list) => list.map((n) => (n.id === item.id ? { ...n, read: true } : n)));
      setUnread((n) => Math.max(0, n - 1));
      void markNotificationRead(item.id).catch(() => undefined);
    }
    setOpen(false);
    if (item.link) navigate(item.link);
  };

  const readAll = async () => {
    await markAllNotificationsRead().catch(() => undefined);
    setItems((list) => list.map((n) => ({ ...n, read: true })));
    setUnread(0);
  };

  return (
    <div className="tn-bell" ref={box}>
      <button
        type="button"
        className="tn-bell-button"
        onClick={() => setOpen(!open)}
        aria-expanded={open}
        aria-label={unread ? `Notifications, ${unread} unread` : "Notifications"}
      >
        <span aria-hidden="true">🔔</span>
        {unread > 0 && <span className="tn-bell-count">{unread > 9 ? "9+" : unread}</span>}
      </button>
      {open && (
        <div className="tn-menu tn-notes" role="menu">
          <div className="tn-notes-head">
            <strong>Notifications</strong>
            {unread > 0 && (
              <button type="button" className="btn btn-small" onClick={() => void readAll()}>
                Mark all read
              </button>
            )}
          </div>
          {items.length === 0 ? (
            <p className="muted small tn-notes-empty">Nothing yet. You will see approvals and plans here.</p>
          ) : (
            items.map((item) => (
              <button
                key={item.id}
                type="button"
                role="menuitem"
                className={`tn-note${item.read ? "" : " unread"}`}
                onClick={() => void openItem(item)}
              >
                <strong>{item.title}</strong>
                {item.body && <span>{item.body}</span>}
                <small>{ago(item.created_at)}</small>
              </button>
            ))
          )}
        </div>
      )}
    </div>
  );
}
