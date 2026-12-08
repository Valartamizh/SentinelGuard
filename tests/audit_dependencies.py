"""Check resolved runtime package names and versions against public OSV advisories."""
import argparse
import json
import re
import subprocess
from importlib.metadata import version
from pathlib import Path
from urllib.request import Request, urlopen


def inventory(maven_file, container):
    packages = set()
    for line in maven_file.read_text(encoding="utf-8").splitlines():
        clean = re.sub(r"\x1b\[[0-9;]*m", "", line).split(" --")[0].strip()
        parts = clean.split(":")
        if len(parts) >= 5 and parts[-1] in {"compile", "runtime"}:
            packages.add(("Maven", ":".join(parts[:2]), parts[-2]))
    if not packages:
        raise ValueError("No Maven runtime dependencies found")
    installed = subprocess.check_output(["docker", "exec", container, "python", "-m", "pip", "list", "--format=json"], text=True)
    packages.update(("PyPI", p["name"], p["version"]) for p in json.loads(installed))
    for name in ("requests", "certifi", "charset-normalizer", "idna", "urllib3", "psutil", "python-dotenv"):
        packages.add(("PyPI", name, version(name)))
    return sorted(packages)


def audit(packages):
    findings = []
    for start in range(0, len(packages), 100):
        batch = packages[start:start + 100]
        queries = [{"package": {"ecosystem": system, "name": name}, "version": v} for system, name, v in batch]
        request = Request("https://api.osv.dev/v1/querybatch", data=json.dumps({"queries": queries}).encode(),
                          headers={"Content-Type": "application/json"})
        with urlopen(request, timeout=25) as response:
            results = json.load(response)["results"]
        for (system, name, v), result in zip(batch, results, strict=True):
            ids = sorted(item["id"] for item in result.get("vulns", []))
            if ids:
                findings.append({"ecosystem": system, "name": name, "version": v, "advisories": ids})
    return {"source": "OSV querybatch", "packageVersionsChecked": len(packages), "packagesWithFindings": findings}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--maven-list", type=Path, required=True)
    parser.add_argument("--ai-container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = audit(inventory(args.maven_list, args.ai_container))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Checked {report['packageVersionsChecked']} package versions, {len(report['packagesWithFindings'])} with advisories.")
