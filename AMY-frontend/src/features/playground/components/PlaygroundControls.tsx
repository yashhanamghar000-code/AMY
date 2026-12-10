import type { Target } from "../engine/scene";

export function PlaygroundControls({
  onZoomIn,
  onZoomOut,
  onReset,
  onFind,
  onSelect,
}: {
  onZoomIn: () => void;
  onZoomOut: () => void;
  onReset: () => void;
  onFind: () => void;
  onSelect: (target: Target) => void;
}) {
  return (
    <div className="pg-controls">
      <nav className="pg-objects" aria-label="Scene objects">
        <button type="button" onClick={() => onSelect("agent")}>AMY</button>
        <button type="button" onClick={() => onSelect("workstation")}>Workstation</button>
        <button type="button" onClick={() => onSelect("board")}>Task board</button>
      </nav>
      <div className="pg-zoom" role="group" aria-label="Camera">
        <button type="button" onClick={onZoomIn} aria-label="Zoom in">+</button>
        <button type="button" onClick={onZoomOut} aria-label="Zoom out">−</button>
        <button type="button" onClick={onFind} aria-label="Find AMY" title="Find AMY">◎</button>
        <button type="button" onClick={onReset} aria-label="Reset view" title="Reset view">⟲</button>
      </div>
    </div>
  );
}
