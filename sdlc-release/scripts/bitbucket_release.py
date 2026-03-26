#!/usr/bin/env python3
"""Bitbucket Cloud helper for sdlc-release."""

from __future__ import annotations

import argparse
import os
import sys
import urllib.parse
from typing import Any

from atlassian_http import AtlassianApiError, build_url, emit_json, paged_get, request_json, resolve_auth_headers


DEFAULT_BASE_URL = "https://api.bitbucket.org/2.0"


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    try:
        headers = resolve_auth_headers(
            "bitbucket",
            bearer_env=args.bearer_env,
            basic_user_env=args.basic_user_env,
            basic_secret_env=args.basic_secret_env,
        )
        headers["Accept"] = "application/json"

        base_url = args.base_url or os.getenv("BITBUCKET_BASE_URL", DEFAULT_BASE_URL)

        if args.command == "branching-model":
            payload = get_branching_model(base_url, headers, args)
        elif args.command == "compare":
            payload = compare_refs(base_url, headers, args)
        elif args.command == "get-branch":
            payload = get_branch(base_url, headers, args.workspace, args.repo, args.branch, args.dry_run)
        elif args.command == "create-branch":
            payload = create_branch(base_url, headers, args)
        else:
            raise AtlassianApiError(f"Unknown command: {args.command}")
    except AtlassianApiError as exc:
        error = {"error": str(exc)}
        if exc.status is not None:
            error["status"] = exc.status
        if exc.body is not None:
            error["body"] = exc.body
        emit_json(error)
        return 1

    emit_json(payload)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Inspect Bitbucket Cloud release diffs and branches for sdlc-release."
    )
    parser.add_argument("--base-url", help="Bitbucket API base URL. Defaults to BITBUCKET_BASE_URL or Cloud v2.")
    parser.add_argument("--bearer-env", help="Override the bearer token env var name.")
    parser.add_argument("--basic-user-env", help="Override the basic-auth username env var name.")
    parser.add_argument("--basic-secret-env", help="Override the basic-auth secret env var name.")
    parser.add_argument("--dry-run", action="store_true", help="Print request details without sending writes.")

    subparsers = parser.add_subparsers(dest="command", required=True)

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("workspace")
    common.add_argument("repo")

    branch_model = subparsers.add_parser("branching-model", parents=[common], help="Fetch effective branching model.")
    branch_model.set_defaults(command="branching-model")

    compare = subparsers.add_parser("compare", parents=[common], help="Fetch diffstat summary for source..target.")
    compare.add_argument("source")
    compare.add_argument("target")
    compare.add_argument("--topic", action="store_true", help="Use Bitbucket's topic diff mode.")
    compare.add_argument("--limit", type=int, default=200, help="Maximum file entries to include in the output.")
    compare.set_defaults(command="compare")

    get_branch_cmd = subparsers.add_parser("get-branch", parents=[common], help="Get a branch.")
    get_branch_cmd.add_argument("branch")
    get_branch_cmd.set_defaults(command="get-branch")

    create_branch_cmd = subparsers.add_parser("create-branch", parents=[common], help="Create a branch.")
    create_branch_cmd.add_argument("new_branch")
    target_group = create_branch_cmd.add_mutually_exclusive_group(required=True)
    target_group.add_argument("--target-branch", help="Existing branch whose tip should be used as the target hash.")
    target_group.add_argument("--target-hash", help="Explicit target commit hash.")
    create_branch_cmd.add_argument(
        "--skip-if-exists",
        action="store_true",
        help="Return the existing branch instead of failing when the target branch already exists.",
    )
    create_branch_cmd.add_argument("--verify", action="store_true", help="Fetch the branch after creation.")
    create_branch_cmd.set_defaults(command="create-branch")

    return parser


def get_branching_model(base_url: str, headers: dict[str, str], args: argparse.Namespace) -> Any:
    path = f"/repositories/{quote(args.workspace)}/{quote(args.repo)}/effective-branching-model"
    url = build_url(base_url, path)
    return request_json("GET", url, headers, dry_run=args.dry_run)


def compare_refs(base_url: str, headers: dict[str, str], args: argparse.Namespace) -> Any:
    spec = quote(f"{args.source}..{args.target}")
    path = f"/repositories/{quote(args.workspace)}/{quote(args.repo)}/diffstat/{spec}"
    url = build_url(base_url, path, query={"topic": str(args.topic).lower() if args.topic else None})
    rows = paged_get(url, headers, dry_run=args.dry_run)
    if args.dry_run:
        return {"command": "compare", "request": rows[0]}

    files = []
    status_counts: dict[str, int] = {}
    total_added = 0
    total_removed = 0
    for row in rows:
        status = row.get("status", "unknown")
        status_counts[status] = status_counts.get(status, 0) + 1
        total_added += row.get("lines_added", 0)
        total_removed += row.get("lines_removed", 0)
        files.append(
            {
                "path": extract_path(row),
                "status": status,
                "lines_added": row.get("lines_added", 0),
                "lines_removed": row.get("lines_removed", 0),
            }
        )

    return {
        "workspace": args.workspace,
        "repo": args.repo,
        "source": args.source,
        "target": args.target,
        "topic": args.topic,
        "summary": {
            "files_changed": len(rows),
            "lines_added": total_added,
            "lines_removed": total_removed,
            "by_status": status_counts,
        },
        "files": files[: args.limit],
        "truncated": max(0, len(files) - args.limit),
    }


def get_branch(
    base_url: str,
    headers: dict[str, str],
    workspace: str,
    repo: str,
    branch: str,
    dry_run: bool,
) -> Any:
    path = f"/repositories/{quote(workspace)}/{quote(repo)}/refs/branches/{quote(branch)}"
    url = build_url(base_url, path)
    return request_json("GET", url, headers, dry_run=dry_run)


def create_branch(base_url: str, headers: dict[str, str], args: argparse.Namespace) -> Any:
    if args.skip_if_exists:
        try:
            existing = get_branch(base_url, headers, args.workspace, args.repo, args.new_branch, args.dry_run)
            if args.dry_run:
                return {
                    "command": "create-branch",
                    "request": existing,
                    "note": "Dry run cannot determine whether the branch already exists.",
                }
            return {"status": "exists", "branch": existing}
        except AtlassianApiError as exc:
            if exc.status != 404:
                raise

    target_hash = args.target_hash
    if args.target_branch:
        target_payload = get_branch(base_url, headers, args.workspace, args.repo, args.target_branch, args.dry_run)
        if args.dry_run:
            return {
                "command": "create-branch",
                "resolve_target_branch": target_payload,
                "request": {
                    "method": "POST",
                    "url": build_url(
                        base_url,
                        f"/repositories/{quote(args.workspace)}/{quote(args.repo)}/refs/branches",
                    ),
                    "body": {
                        "name": args.new_branch,
                        "target": {"hash": f"<resolved from {args.target_branch}>"},
                    },
                },
            }
        target_hash = target_payload["target"]["hash"]

    if not target_hash:
        raise AtlassianApiError("A target hash is required.")

    url = build_url(
        base_url,
        f"/repositories/{quote(args.workspace)}/{quote(args.repo)}/refs/branches",
    )
    payload = {"name": args.new_branch, "target": {"hash": target_hash}}
    created = request_json("POST", url, headers, body=payload, dry_run=args.dry_run)
    if args.dry_run:
        return {"command": "create-branch", "request": created}

    result: dict[str, Any] = {"status": "created", "branch": created}
    if args.verify:
        result["verification"] = get_branch(base_url, headers, args.workspace, args.repo, args.new_branch, False)
    return result


def quote(value: str) -> str:
    return urllib.parse.quote(value, safe="")


def extract_path(diff_row: dict[str, Any]) -> str | None:
    new_path = diff_row.get("new", {}).get("path")
    old_path = diff_row.get("old", {}).get("path")
    return new_path or old_path


if __name__ == "__main__":
    sys.exit(main())
