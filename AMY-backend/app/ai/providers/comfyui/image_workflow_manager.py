"""
Loads ComfyUI workflow templates and fills in the generation parameters.

A template is a JSON file in ``workflows/`` (or ``COMFYUI_WORKFLOW_DIR``):

    {
      "meta": {
        "name": "...", "description": "...", "output_node": "9",
        "uses_negative_prompt": true,
        "bindings": {"positive": ["6", "text"], "width": ["5", "width"], ...}
      },
      "workflow": { ... ComfyUI "Save (API format)" export ... }
    }

``bindings`` map AMY parameter names to ``[node_id, input_name]``. To use
another model or graph, export it from ComfyUI in API format, wrap it like
this and set ``COMFYUI_WORKFLOW=<file name>``. No Python change needed.

Known parameters: checkpoint, positive, negative, width, height, seed,
steps, cfg, filename_prefix; image-to-image also image, denoise,
sampler_name, scheduler. Unbound parameters are skipped.
"""

import copy
import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.ai.exceptions import AIConfigurationError

BUILTIN_DIR = Path(__file__).parent / "workflows"
_NAME = re.compile(r"^[A-Za-z0-9_.-]+$")


@dataclass(frozen=True)
class WorkflowTemplate:
    name: str
    description: str
    output_node: str | None
    uses_negative_prompt: bool
    bindings: dict[str, tuple[str, str]]
    workflow: dict[str, Any]

    def build(self, values: dict[str, Any]) -> dict[str, Any]:
        graph = copy.deepcopy(self.workflow)
        for key, value in values.items():
            if value is None or key not in self.bindings:
                continue
            node_id, input_name = self.bindings[key]
            node = graph.get(node_id)
            if node is None:
                raise AIConfigurationError("The image workflow template is invalid.")
            node.setdefault("inputs", {})[input_name] = value
        return graph

    def default(self, key: str) -> Any:
        if key not in self.bindings:
            return None
        node_id, input_name = self.bindings[key]
        return (self.workflow.get(node_id) or {}).get("inputs", {}).get(input_name)


def _load(path: Path) -> WorkflowTemplate:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        meta = data["meta"]
        workflow = data["workflow"]
        bindings = {k: (str(v[0]), str(v[1])) for k, v in meta["bindings"].items()}
    except (OSError, ValueError, KeyError, TypeError, IndexError) as exc:
        raise AIConfigurationError("The image workflow template is invalid.") from exc
    return WorkflowTemplate(
        name=str(meta.get("name") or path.stem),
        description=str(meta.get("description") or ""),
        output_node=str(meta["output_node"]) if meta.get("output_node") else None,
        uses_negative_prompt=bool(meta.get("uses_negative_prompt", True)),
        bindings=bindings,
        workflow=workflow,
    )


class ImageWorkflowManager:
    def __init__(self, extra_dir: Path | None = None) -> None:
        self.dirs = [d for d in (extra_dir, BUILTIN_DIR) if d]

    def available(self) -> list[str]:
        names: list[str] = []
        for directory in self.dirs:
            if directory.is_dir():
                for path in sorted(directory.glob("*.json")):
                    if path.stem not in names:
                        names.append(path.stem)
        return names

    def get(self, name: str) -> WorkflowTemplate:
        if not _NAME.match(name or ""):
            raise AIConfigurationError("The image workflow name is invalid.")
        stem = name[:-5] if name.endswith(".json") else name
        for directory in self.dirs:
            path = directory / f"{stem}.json"
            if path.is_file():
                return _cached(str(path), path.stat().st_mtime)
        raise AIConfigurationError("The image workflow template was not found.")


@lru_cache(maxsize=16)
def _cached(path: str, mtime: float) -> WorkflowTemplate:
    return _load(Path(path))
