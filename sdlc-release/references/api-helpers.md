# API Helpers

These helper scripts are intentionally narrower than the skill itself.

- The skill owns release gates, sequencing, and stop conditions.
- The scripts own deterministic API work that repeats across releases.
- The current scripts target Atlassian Cloud APIs. If your organization uses Bitbucket Server/Data Center or Jira Server/Data Center, adapt the endpoints before using them for writes.

## Environment Variables

### Bitbucket Cloud

- `BITBUCKET_BASE_URL`
  Default: `https://api.bitbucket.org/2.0`
- Authentication: choose one
  - `BITBUCKET_BEARER_TOKEN`
  - `BITBUCKET_USERNAME` and `BITBUCKET_APP_PASSWORD`

### Jira Cloud

- `JIRA_BASE_URL`
  Example: `https://example.atlassian.net`
- Authentication: choose one
  - `JIRA_BEARER_TOKEN`
  - `JIRA_USER_EMAIL` and `JIRA_API_TOKEN`

## Bitbucket Helper

The Bitbucket helper supports:

- `branching-model`: inspect effective release and production conventions
- `compare`: fetch diffstat summary for `source..target`
- `get-branch`: inspect an existing branch
- `create-branch`: create a branch from a target branch tip or explicit hash

Example commands:

```bash
python3 scripts/bitbucket_release.py branching-model my-workspace my-repo --dry-run
python3 scripts/bitbucket_release.py compare my-workspace my-repo release/1.2.3 main --dry-run
python3 scripts/bitbucket_release.py create-branch my-workspace my-repo release/1.2.3 --target-branch main --skip-if-exists --dry-run
```

## Jira Helper

The Jira helper supports:

- `list-versions`: inspect current project versions
- `create-version`: create a release version with duplicate checks
- `create-issue`: create a release issue with optional labels, components, fix versions, and extra fields

Example commands:

```bash
python3 scripts/jira_release.py list-versions REL --dry-run
python3 scripts/jira_release.py create-version REL 1.2.3 --description "March release" --skip-if-exists --dry-run
python3 scripts/jira_release.py create-issue REL Release "Release 1.2.3" --description-file release-note.md --label release --dry-run
```

## Design Rules

- Use `--dry-run` first for every write action.
- Keep credentials in env vars only.
- Prefer exact branch names, commit SHAs, project keys, and issue types instead of inferred values.
- For Jira custom fields or complex payloads, pass extra JSON with `--field-json` or `--update-json`.
