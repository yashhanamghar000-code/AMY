import { Link } from "../../../app/router";
import { useAgentLive } from "../AgentLiveContext";
import { intentLabel, isActive, skillLabel, type FeedItem, type LiveTask } from "../agentModel";
import type { Target } from "../engine/scene";
import { ago, clock, STATUS_TEXT } from "../format";
import { AgentDetails } from "./AgentPanel";
import { FloatingPanel, Progress, Row } from "./FloatingPanel";

export type Selection =
  | { type: Target }
  | { type: "event"; item: FeedItem }
  | { type: "task"; id: string };

const TITLE: Record<string, string> = {
  agent: "AMY · AGENT",
  workstation: "WORKSTATION",
  board: "TASK BOARD",
  inbox: "INBOX",
  beacon: "PUBLISH BEACON",
  event: "EVENT",
  task: "TASK",
};

function Timeline({ items, onSelect }: { items: FeedItem[]; onSelect: (s: Selection) => void }) {
  if (!items.length) return <p className="dim">No events recorded for this in this session.</p>;
  return (
    <ol className="mini-feed">
      {items.slice(0, 12).map((item) => (
        <li key={item.id}>
          <button type="button" onClick={() => onSelect({ type: "event", item })}>
            <time>{clock(item.at)}</time> {item.title}
            {item.detail ? <small> — {item.detail}</small> : null}
          </button>
        </li>
      ))}
    </ol>
  );
}

function TaskFacts({ task }: { task: LiveTask }) {
  return (
    <>
      <Row label="Task">{task.command || intentLabel(task.intent) || task.id}</Row>
      <Row label="Status">{STATUS_TEXT[task.status] ?? task.status}</Row>
      {task.intent && <Row label="Type">{intentLabel(task.intent)}</Row>}
      {task.skill && <Row label="Skill">{skillLabel(task.skill)}</Row>}
      {task.progress !== null && (
        <Row label="Progress">
          <Progress value={task.progress} />
        </Row>
      )}
      {task.createdAt && <Row label="Received">{ago(task.createdAt)}</Row>}
      {task.error && (
        <Row label="Error">
          <span className="err">{task.error}</span>
        </Row>
      )}
      {task.postId && (
        <Row label="Result">
          <Link to={`/posts?post=${encodeURIComponent(task.postId)}`}>Open the post →</Link>
        </Row>
      )}
    </>
  );
}

function TaskList({ title, tasks, onSelect }: { title: string; tasks: LiveTask[]; onSelect: (s: Selection) => void }) {
  return (
    <div className="board-col">
      <h4>
        {title} <span>{tasks.length}</span>
      </h4>
      {tasks.length === 0 && <p className="dim">—</p>}
      <ul>
        {tasks.slice(0, 8).map((t) => (
          <li key={t.id}>
            <button type="button" onClick={() => onSelect({ type: "task", id: t.id })}>
              {t.command || intentLabel(t.intent) || t.id}
              <small>{ago(t.updatedAt ?? t.createdAt)}</small>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function InspectPanel({ selection, onSelect, onClose }: { selection: Selection; onSelect: (s: Selection) => void; onClose: () => void }) {
  const { state, view } = useAgentLive();
  const all = state.order.map((id) => state.tasks[id]);
  const newest = (a: LiveTask, b: LiveTask) => (b.updatedAt ?? b.createdAt ?? 0) - (a.updatedAt ?? a.createdAt ?? 0);
  let body;

  switch (selection.type) {
    case "agent":
      body = (
        <>
          <AgentDetails />
          <h4 className="fp-sub">Recent activity</h4>
          <Timeline items={state.feed} onSelect={onSelect} />
        </>
      );
      break;
    case "workstation": {
      const task = view.current ?? view.lastCompleted;
      body = task ? (
        <>
          <p className="dim">{view.current ? "Working on now" : "Last finished here"}</p>
          <TaskFacts task={task} />
          <h4 className="fp-sub">Activity for this task</h4>
          <Timeline items={state.feed.filter((f) => f.taskId === task.id)} onSelect={onSelect} />
        </>
      ) : (
        <p className="dim">The workstation is free. AMY sits down here when she works on a task.</p>
      );
      break;
    }
    case "board": {
      const pending = all.filter((t) => t.status === "QUEUED" || t.status === "CREATED");
      const active = all.filter((t) => isActive(t) && !pending.includes(t));
      const done = all.filter((t) => t.status === "COMPLETED").sort(newest);
      const failed = all.filter((t) => t.status === "FAILED" || t.status === "CANCELLED").sort(newest);
      body = (
        <div className="board-cols">
          <TaskList title="Pending" tasks={pending} onSelect={onSelect} />
          <TaskList title="Active" tasks={active} onSelect={onSelect} />
          <TaskList title="Completed" tasks={done} onSelect={onSelect} />
          {failed.length > 0 && <TaskList title="Failed / cancelled" tasks={failed} onSelect={onSelect} />}
        </div>
      );
      break;
    }
    case "inbox": {
      const received = state.feed.filter((f) => f.kind === "received");
      body = (
        <>
          <p className="dim">New tasks land here, then go to the task board. Give AMY a task in the console below.</p>
          <Timeline items={received} onSelect={onSelect} />
        </>
      );
      break;
    }
    case "beacon": {
      const posts = state.feed.filter((f) => f.kind === "post" || f.event.type === "post.publish_failed");
      body = (
        <>
          <p className="dim">Lights up green when a post is published on LinkedIn, red when a scheduled publish fails.</p>
          <Timeline items={posts} onSelect={onSelect} />
          <p>
            <Link to="/calendar">Calendar →</Link> · <Link to="/posts">Posts →</Link>
          </p>
        </>
      );
      break;
    }
    case "event": {
      const { item } = selection;
      const e = item.event;
      body = (
        <>
          <Row label="What">{item.title}</Row>
          {item.detail && <Row label="Detail">{item.detail}</Row>}
          <Row label="Time">{clock(item.at)}</Row>
          <Row label="Event">
            <code>{e.type}</code>
          </Row>
          {e.agent && <Row label="Skill">{skillLabel(e.agent)}</Row>}
          {typeof e.progress === "number" && <Row label="Progress">{e.progress}%</Row>}
          {item.taskId && state.tasks[item.taskId] && (
            <button type="button" className="px-btn" onClick={() => onSelect({ type: "task", id: item.taskId! })}>
              Open task
            </button>
          )}
        </>
      );
      break;
    }
    case "task": {
      const task = state.tasks[selection.id];
      body = task ? (
        <>
          <TaskFacts task={task} />
          <h4 className="fp-sub">Timeline</h4>
          <Timeline items={state.feed.filter((f) => f.taskId === task.id)} onSelect={onSelect} />
        </>
      ) : (
        <p className="dim">This task is no longer in the list.</p>
      );
      break;
    }
  }

  return (
    <FloatingPanel title={TITLE[selection.type]} className="pg-inspect" onClose={onClose}>
      {body}
    </FloatingPanel>
  );
}
