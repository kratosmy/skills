---
name: sdlc-release
description: Drive a gated SDLC release workflow across Bitbucket, Jenkins, QA deployment evidence, and JIRA. Use when Codex needs to prepare or execute a release candidate, compare changes between branches or tags, create release or production branches, deploy to QA for validation, verify CI/CD health, collect test evidence, or create a release JIRA ticket or version record.
---

# SDLC Release

## Overview

Use this skill to run a controlled release workflow with explicit gates and evidence. Build release context first, then inspect the Bitbucket diff, create the correct release or prod branch, deploy to QA, verify Jenkins, and only then create the JIRA release record.

Read [references/release-evidence-and-jira.md](references/release-evidence-and-jira.md) when you need the evidence checklist, branch decision rules, or the JIRA payload template.
Read [references/api-helpers.md](references/api-helpers.md) when you need the Cloud API helper scripts, env vars, or example commands.

## Quick Start

1. Collect the minimum release inputs:
   - Bitbucket workspace or repo
   - source branch and compare base branch or tag
   - release identifier or target version
   - branch naming convention
   - Jenkins jobs or pipeline names
   - QA environment and deployment path
   - JIRA project, issue type, and release/version convention
2. Decide the mode:
   - dry run: inspect and prepare commands or payloads only
   - execute: perform remote writes after prerequisites are confirmed
3. Refuse to guess service state. If Bitbucket, Jenkins, QA, or JIRA access is missing, report the gap and stop at the last verified point.
4. Prefer the bundled API helpers for repeatable remote work:
   - `python3 scripts/bitbucket_release.py compare ... --dry-run`
   - `python3 scripts/bitbucket_release.py create-branch ... --dry-run`
   - `python3 scripts/jira_release.py create-version ... --dry-run`
   - `python3 scripts/jira_release.py create-issue ... --dry-run`

## Workflow

### 1. Build Release Context

- Determine the release identifier, source branch, compare base, target branch convention, QA target, and rollback target.
- Detect existing team conventions from remote branches, deployment jobs, or recent release tickets instead of inventing names.
- Surface missing inputs before touching remote systems.

### 2. Inspect the Bitbucket Diff

- Compare the source branch against the agreed base branch or tag.
- Summarize commits, pull requests, authors, risky files, database migrations, config changes, feature flags, and rollback concerns.
- Flag blockers early: open review items, missing approvals, unresolved conflicts, red checks, untracked schema changes, or deployment prerequisites that are not documented.
- Produce a release scope summary before branch creation.
- For Bitbucket Cloud automation, use [scripts/bitbucket_release.py](scripts/bitbucket_release.py) for branching-model lookup, diffstat collection, branch inspection, and branch creation.

### 3. Plan and Create the Release or Prod Branch

- Follow the repo's existing naming convention. Common patterns include `release/<version>` and `prod/<version>`.
- If the repo uses both `release/*` and `prod/*`, create the release branch from the approved source first and defer the prod branch until QA evidence is complete unless the user explicitly requests both immediately.
- Before any remote branch creation, show the exact source ref, target ref, and expected commit SHA unless the user already asked for direct execution.
- After creation, verify that the new branch points to the intended commit.

### 4. Deploy to QA and Collect Evidence

- Trigger or monitor the QA deployment from the verified release candidate branch or artifact.
- Collect evidence as part of the gate, not as an afterthought: build number, artifact version, commit SHA, environment URL, deployment time, test suites executed, screenshots, logs, and sign-off notes.
- Treat missing evidence as a failed gate even if the deployment itself succeeds.

### 5. Check Jenkins Status

- Verify the relevant Jenkins pipeline or jobs for the release candidate: build, automated tests, deployment job, and post-deploy checks.
- Reject `FAILED`, `ABORTED`, `UNSTABLE`, or partially complete runs unless the user explicitly accepts the risk.
- Prefer exact build URLs, build numbers, and timestamps in the final report and JIRA body.

### 6. Create the Release JIRA Record

- Create the JIRA release issue only after the Bitbucket diff, branch verification, QA evidence, and Jenkins status are complete.
- Populate the record with release scope, included refs, QA evidence links, pipeline links, rollback plan, approvers, and open risks.
- If the team uses JIRA Versions or Releases instead of a standard issue type, adapt to that process rather than forcing a ticket.
- Use the template in [references/release-evidence-and-jira.md](references/release-evidence-and-jira.md).
- For Jira Cloud automation, use [scripts/jira_release.py](scripts/jira_release.py) to list versions, create a version, or create a release issue with a structured payload.

### 7. Close with a Gate Summary

- Report the release identifier, compare range, branch names, deployment result, evidence location, Jenkins outcome, JIRA key or version, blockers, and next recommended action.
- Separate completed gates from outstanding gates so the release state is auditable.

## Gate Rules

- Stop before branch creation if the Bitbucket diff is incomplete or high-risk changes are unexplained.
- Stop before QA deployment if the intended branch and commit are not verified.
- Stop before JIRA creation if Jenkins is not green or QA evidence is incomplete.
- Escalate uncertainties instead of guessing: branch naming, compare base, job names, environment URLs, approvers, or JIRA project keys.

## Live-System Safety

- Prefer read-only inspection first.
- For remote writes such as Bitbucket branch creation, Jenkins deployment triggers, and JIRA creation, confirm intent unless the user explicitly asked to execute that step.
- Run the API helpers with `--dry-run` first unless the user has already requested execution.
- Never claim a branch, deployment, build, or JIRA record was created without the returned ID, URL, or commit SHA.
- Preserve auditability by keeping commit SHAs, build IDs, timestamps, and links together.

## Resources

- [references/release-evidence-and-jira.md](references/release-evidence-and-jira.md): required inputs, branch decision rules, QA evidence checklist, and JIRA body template.
- [references/api-helpers.md](references/api-helpers.md): Cloud API assumptions, env vars, and example helper-script usage.
- [scripts/bitbucket_release.py](scripts/bitbucket_release.py): Bitbucket Cloud diff, branching-model, branch lookup, and branch creation.
- [scripts/jira_release.py](scripts/jira_release.py): Jira Cloud version listing, version creation, and release issue creation.
