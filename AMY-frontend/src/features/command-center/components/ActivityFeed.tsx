import { useCommandCenter } from "../../../contexts/CommandCenterContext";

export function ActivityFeed() {
  const { activities } = useCommandCenter();

  return (
    <div className="activity-panel panel">
      <div className="panel-heading">
        <span>LIVE ACTIVITY</span>
        <span>{activities.length} EVENTS</span>
      </div>

      <div className="activity-feed">
        {activities.slice(0, 6).map((activity) => (
          <div className="activity-row" key={activity.id}>
            <span className="activity-indicator" />
            <div className="activity-copy">
              <strong>{activity.agent}</strong>
              <span>{activity.text}</span>
            </div>
            <time>{activity.time}</time>
          </div>
        ))}
      </div>
    </div>
  );
}
