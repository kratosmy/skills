#!/usr/bin/env python3
"""Jira Cloud helper for sdlc-release."""

from __future__ import annotations

import argparse
import os
import sys
import urllib.parse
from typing import Any

from atlassian_http import AtlassianApiError, build_url, emit_json, load_json_input, parse_key_value_pairs, request_json, resolve_auth_headers


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    try:
        headers = resolve_auth_headers(
            "jira",
            bearer_env=args.bearer_env,
            basic_user_env=args.basic_user_env,
            basic_secret_env=args.basic_secret_env,
        )
        headers["Accept"] = "application/json"

        base_url = args.base_url or os.getenv("JIRA_BASE_URL")
        if not base_url:
            raise AtlassianApiError("Missing JIRA_BASE_URL or --base-url for Jira Cloud.")

        if args.command == "list-versions":
            payload = list_versions(base_url, headers, args.project, args.dry_run)
        elif args.command == "create-version":
            payload = create_version(base_url, headers, args)
        elif args.command == "create-issue":
            payload = create_issue(base_url, headers, args)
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
    parser = argparse.ArgumentParser(description="Create Jira Cloud versions and release issues for sdlc-release.")
    parser.add_argument("--base-url", help="Jira base URL, for example https://example.atlassian.net")
    parser.add_argument("--bearer-env", help="Override the bearer token env var name.")
    parser.add_argument("--basic-user-env", help="Override the basic-auth username env var name.")
    parser.add_argument("--basic-secret-env", help="Override the basic-auth secret env var name.")
    parser.add_argument("--dry-run", action="store_true", help="Print request details without sending writes.")

    subparsers = parser.add_subparsers(dest="command", required=True)

    list_versions_cmd = subparsers.add_parser("list-versions", help="List project versions.")
    list_versions_cmd.add_argument("project")
    list_versions_cmd.set_defaults(command="list-versions")

    create_version_cmd = subparsers.add_parser("create-version", help="Create a project version.")
    create_version_cmd.add_argument("project")
    create_version_cmd.add_argument("name")
    create_version_cmd.add_argument("--description")
    create_version_cmd.add_argument("--start-date", help="YYYY-MM-DD")
    create_version_cmd.add_argument("--release-date", help="YYYY-MM-DD")
    create_version_cmd.add_argument("--released", action="store_true")
    create_version_cmd.add_argument("--archived", action="store_true")
    create_version_cmd.add_argument("--skip-if-exists", action="store_true")
    create_version_cmd.set_defaults(command="create-version")

    create_issue_cmd = subparsers.add_parser("create-issue", help="Create a release issue.")
    create_issue_cmd.add_argument("project")
    create_issue_cmd.add_argument("issue_type")
    create_issue_cmd.add_argument("summary")
    create_issue_cmd.add_argument("--description")
    create_issue_cmd.add_argument("--description-file")
    create_issue_cmd.add_argument("--label", action="append", default=[])
    create_issue_cmd.add_argument("--component", action="append", default=[])
    create_issue_cmd.add_argument("--fix-version", action="append", default=[])
    create_issue_cmd.add_argument("--parent")
    create_issue_cmd.add_argument("--assignee-account-id")
    create_issue_cmd.add_argument(
        "--custom-field",
        action="append",
        default=[],
        help="Add or override a field with key=value. JSON values are supported.",
    )
    create_issue_cmd.add_argument(
        "--field-json",
        help="Path to a JSON file or inline JSON object merged into fields.",
    )
    create_issue_cmd.add_argument(
        "--update-json",
        help="Path to a JSON file or inline JSON object used as the Jira update block.",
    )
    create_issue_cmd.set_defaults(command="create-issue")

    return parser


def list_versions(base_url: str, headers: dict[str, str], project: str, dry_run: bool) -> Any:
    url = build_url(base_url, f"/rest/api/3/project/{quote(project)}/versions")
    return request_json("GET", url, headers, dry_run=dry_run)


def create_version(base_url: str, headers: dict[str, str], args: argparse.Namespace) -> Any:
    if args.skip_if_exists:
        existing_versions = list_versions(base_url, headers, args.project, args.dry_run)
        if args.dry_run:
            return {
                "command": "create-version",
                "lookup": existing_versions,
                "note": "Dry run cannot determine whether the version already exists.",
            }
        existing = find_version(existing_versions, args.name)
        if existing:
            return {"status": "exists", "version": existing}

    body: dict[str, Any] = {"name": args.name, "project": args.project}
    if args.description:
        body["description"] = args.description
    if args.start_date:
        body["startDate"] = args.start_date
    if args.release_date:
        body["releaseDate"] = args.release_date
    if args.released:
        body["released"] = True
    if args.archived:
        body["archived"] = True

    url = build_url(base_url, "/rest/api/3/version")
    payload = request_json("POST", url, headers, body=body, dry_run=args.dry_run)
    if args.dry_run:
        return {"command": "create-version", "request": payload}
    return {"status": "created", "version": payload}


def create_issue(base_url: str, headers: dict[str, str], args: argparse.Namespace) -> Any:
    description = load_description(args.description, args.description_file)

    fields: dict[str, Any] = {
        "project": {"key": args.project},
        "issuetype": {"name": args.issue_type},
        "summary": args.summary,
    }
    if description:
        fields["description"] = adf_from_text(description)
    if args.label:
        fields["labels"] = args.label
    if args.component:
        fields["components"] = [{"name": name} for name in args.component]
    if args.fix_version:
        fields["fixVersions"] = [{"name": name} for name in args.fix_version]
    if args.parent:
        fields["parent"] = {"key": args.parent}
    if args.assignee_account_id:
        fields["assignee"] = {"accountId": args.assignee_account_id}

    fields.update(parse_key_value_pairs(args.custom_field))
    if args.field_json:
        extra_fields = load_json_input(args.field_json)
        if not isinstance(extra_fields, dict):
            raise AtlassianApiError("--field-json must resolve to a JSON object.")
        fields.update(extra_fields)

    payload: dict[str, Any] = {"fields": fields}
    if args.update_json:
        update_block = load_json_input(args.update_json)
        if not isinstance(update_block, dict):
            raise AtlassianApiError("--update-json must resolve to a JSON object.")
        payload["update"] = update_block

    url = build_url(base_url, "/rest/api/3/issue")
    response = request_json("POST", url, headers, body=payload, dry_run=args.dry_run)
    if args.dry_run:
        return {"command": "create-issue", "request": response}
    return {"status": "created", "issue": response}


def find_version(versions: Any, version_name: str) -> dict[str, Any] | None:
    if not isinstance(versions, list):
        raise AtlassianApiError("Expected list-versions to return a JSON array.", body=versions)
    for version in versions:
        if version.get("name") == version_name:
            return version
    return None


def load_description(inline_value: str | None, file_value: str | None) -> str | None:
    if inline_value and file_value:
        raise AtlassianApiError("Use either --description or --description-file, not both.")
    if file_value:
        with open(file_value, "r", encoding="utf-8") as handle:
            return handle.read().strip()
    return inline_value.strip() if inline_value else None


def adf_from_text(text: str) -> dict[str, Any]:
    paragraphs = []
    for block in text.split("\n\n"):
        content = []
        for line_index, line in enumerate(block.splitlines()):
            if line_index > 0:
                content.append({"type": "hardBreak"})
            if line:
                content.append({"type": "text", "text": line})
        if not content:
            content = [{"type": "text", "text": ""}]
        paragraphs.append({"type": "paragraph", "content": content})
    return {"type": "doc", "version": 1, "content": paragraphs}


def quote(value: str) -> str:
    return urllib.parse.quote(value, safe="")


if __name__ == "__main__":
    sys.exit(main())
