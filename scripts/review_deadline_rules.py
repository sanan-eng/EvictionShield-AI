"""Audit deadline rule metadata and independent signatures; read-only, no network access."""

import argparse
from datetime import date
from pathlib import Path

import yaml

from rules.approval import fingerprint, review_blockers
from rules.engine import load_rule

ROOT = Path(__file__).resolve().parents[1]


def audit(root: Path, state: str | None, *, require_ready: bool, show_hash: bool) -> int:
    """Report structural readiness only; never activate or edit a rule."""
    folders = (
        [root / state.lower()]
        if state
        else sorted(
            path
            for path in root.iterdir()
            if path.is_dir() and len(path.name) == 2 and path.name.isalpha()
        )
    )
    paths = [path for folder in folders for path in sorted(folder.glob("*.yaml"))]
    if not paths:
        print("No matching rule files; jurisdiction/notice type is unsupported.")
        return 1
    ready = pending = invalid = 0
    today = date.today()
    for path in paths:
        try:
            rule = load_rule(path)
        except (ValueError, OSError, yaml.YAMLError):
            print(f"{path.parent.name.upper()}/{path.name}: INVALID RULE FILE")
            invalid += 1
            continue
        blockers = review_blockers(rule, today, root=root)
        if rule.state.lower() != path.parent.name or rule.notice_type != path.stem:
            blockers.append("Rule does not match its state/notice path")
        if blockers:
            pending += 1
            print(f"{rule.rule_id}: BLOCKED (legal review pending or invalid)")
            for blocker in blockers:
                print("  - " + blocker)
        else:
            ready += 1
            print(f"{rule.rule_id}: SIGNED EXTERNAL REVIEW ACCEPTED (case gates still required)")
        if show_hash:
            print("  Content fingerprint only (NOT approval): " + fingerprint(rule))
    print(f"Rule audit: {ready} metadata-ready; {pending} blocked; {invalid} invalid.")
    print("Source research and reviewer checklist: docs/deadline-rule-candidates.md")
    print("No legal approval is granted by this audit. No date is calculated.")
    return int(bool(invalid) or (require_ready and bool(pending)))


def main() -> int:
    """Inspect local YAML without sending any case data."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=str.upper, metavar="STATE")
    parser.add_argument(
        "--require-ready",
        action="store_true",
        help="Return nonzero if any selected rule remains blocked.",
    )
    parser.add_argument(
        "--fingerprint",
        action="store_true",
        help="Show current content hash for manual review; does not approve.",
    )
    args = parser.parse_args()
    if args.state and (
        len(args.state) != 2 or not args.state.isascii() or not args.state.isalpha()
    ):
        parser.error("Use a two-letter US state code")
    return audit(
        ROOT / "rules", args.state, require_ready=args.require_ready, show_hash=args.fingerprint
    )


if __name__ == "__main__":
    raise SystemExit(main())
