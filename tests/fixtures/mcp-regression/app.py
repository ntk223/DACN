"""Fixed workload input for protocol regression; output is computed inside the sandbox."""
import json
from pathlib import Path

MULTIPLIER = 1
data = json.loads(Path("input.json").read_text())
result = {"run_id": data["run_id"], "total": sum(data["numbers"]) * MULTIPLIER,
          "count": len(data["numbers"])}
Path("result.json").write_text(json.dumps(result))
print(json.dumps(result))
