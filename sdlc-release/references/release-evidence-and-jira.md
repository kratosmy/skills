# Release Evidence And JIRA

Use this reference when running the `sdlc-release` workflow and you need a repeatable checklist or a JIRA payload template.

## Required Inputs

- Release identifier or target version
- Bitbucket repository, source branch, and compare base branch or tag
- Branch naming convention for release and prod
- Jenkins pipeline names or build URLs
- QA deployment target and expected application URL
- JIRA project key, issue type, assignee, and required custom fields
- Rollback target, approvers, and release window if the team requires them

## Branch Decision Rules

- Reuse existing branch patterns from the repository. Do not invent a new naming scheme if the repo already has one.
- If both `release/*` and `prod/*` branches are standard in the repo, prefer this order:
  1. create `release/<version>` from the approved source branch
  2. deploy the release branch to QA
  3. create `prod/<version>` only after QA evidence and green Jenkins checks
- If the team uses only one long-lived branch for production promotion, follow that convention and document the actual target.
- Always capture the source SHA before and after remote branch creation.

## Bitbucket Diff Checklist

- Included commits and pull requests
- Commit authors and ownership hot spots
- Database migrations or data backfills
- Configuration, secret, or environment-specific changes
- Feature flags and rollout toggles
- Breaking API or schema changes
- Rollback complexity
- Missing approvals, merge conflicts, or red quality checks

## QA Evidence Checklist

- Release identifier
- Branch name and commit SHA
- Jenkins build number and artifact version
- QA deployment timestamp
- QA environment URL
- Automated test results with links
- Manual test evidence: screenshots, recordings, exported reports, or test case IDs
- Known issues, waivers, or deferred defects
- Sign-off names and timestamps

## JIRA Release Body Template

```md
h2. Release Summary
* Release ID: <release-id>
* Repository: <workspace/repo>
* Compare range: <base>.. <source>
* Source branch: <source-branch>
* Release branch: <release-branch>
* Prod branch: <prod-branch-or-n/a>

h2. Scope
* Pull requests: <list or link>
* Commits: <count and link>
* Key changes:
** <change-1>
** <change-2>
** <change-3>

h2. QA Validation
* QA environment: <url>
* Deployment time: <timestamp>
* Evidence links:
** Jenkins build: <url>
** Test report: <url>
** Screenshots or artifacts: <url>
* Validation result: <pass/fail/conditional>

h2. Risks And Rollback
* Known risks: <items>
* Rollback target: <branch/tag/build>
* Rollback notes: <summary>

h2. Approval
* Requested by: <name>
* QA sign-off: <name/time>
* Release approver: <name/time>
```

## Final Output Checklist

- Compare range confirmed
- Branch creation confirmed with SHA
- QA deployment confirmed with environment URL
- Jenkins status confirmed with exact build URL
- Evidence packet linked
- JIRA key or version ID recorded
- Remaining blockers or risks stated explicitly
