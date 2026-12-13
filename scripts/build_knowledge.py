"""Build the curated public corpus on the user's machine."""

import argparse
from pathlib import Path

from knowledge.embeddings import BGE
from knowledge.ingest.build import build
from knowledge.schema import load_manifest

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    """Validate manifests or build one/all configured state indexes."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", default="all", help="State code or all")
    parser.add_argument("--validate-only", action="store_true")
    parser.add_argument("--allow-partial", action="store_true")
    args = parser.parse_args()
    paths = sorted((ROOT / "knowledge/sources").glob("*/manifest.yaml"))
    if args.state.lower() != "all":
        paths = [p for p in paths if p.parent.name.lower() == args.state.lower()]
    if not paths:
        print("No matching state manifest.")
        return 1
    try:
        manifests = [load_manifest(p) for p in paths]
        for path, manifest in zip(paths, manifests, strict=True):
            if path.parent.name.lower() != manifest.state.lower():
                raise ValueError("Manifest folder/state mismatch")
            active = sum(s.enabled for s in manifest.sources)
            print(
                f"{manifest.state}: {active} enabled; "
                f"{len(manifest.sources) - active} review-only sources"
            )
        if args.validate_only:
            print("Manifest validation passed; no network or embeddings used.")
            return 0
        model = BGE()
    except (OSError, ValueError, ImportError, RuntimeError) as exc:
        print(f"Preparation failed ({type(exc).__name__}). Check manifest or BGE setup.")
        return 1
    failed = False
    for path, manifest in zip(paths, manifests, strict=True):
        try:
            build(
                path,
                ROOT / "knowledge/index" / manifest.state.lower(),
                allow_partial=args.allow_partial,
                model=model,
            )
        except (OSError, ValueError, ImportError, RuntimeError) as exc:
            print(f"{manifest.state}: build failed ({type(exc).__name__})")
            failed = True
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
