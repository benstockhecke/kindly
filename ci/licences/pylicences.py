"""Lists what is installed in the image, with what each says about its licence; read by publish/notices.py."""

import importlib.metadata as metadata
import json

found = []
for dist in sorted(metadata.distributions(), key=lambda d: d.metadata["Name"].lower()):
    data = dist.metadata
    found.append(
        {
            "name": data["Name"],
            "version": dist.version,
            "expr": data.get("License-Expression"),
            "license": (data.get("License") or "").split("\n")[0][:80],
            "classifiers": [
                c.split(" :: ")[-1] for c in data.get_all("Classifier") or [] if c.startswith("License ::")
            ],
        }
    )
print(json.dumps(found))
