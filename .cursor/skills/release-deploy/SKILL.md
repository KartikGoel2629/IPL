---
name: release-deploy
description: Deploy the application to staging or production, or plan/execute a release. Use when discussing releases, cutting a version, or deploying code. Not for local dev server startup or environment status checks — see "When NOT to use this skill" below.
---

# Release & Deploy Skill

Procedural checklist for cutting a release — loaded on demand, invoked with `/release-deploy`
or pulled in automatically when the conversation is about deploying/releasing.

## When to use this
- Cutting a release, deploying to staging or production, or rolling back a bad deploy.
- Planning a release (what's included, what's the rollout plan) before actually deploying.

## When NOT to use this
- Starting a local dev server or running the app locally — not a deploy.
- Checking current deploy status/version with no intent to deploy — just answer directly.

## Pre-flight checks (before touching the deploy pipeline)

1. Confirm the target branch is up to date with `main` and CI is green on the latest commit —
   never deploy on top of a red or stale pipeline.
2. Confirm `CHANGELOG.md` has an entry for this release (see `documentation.mdc` §4).
3. Confirm no `TODO(blocking)` or unresolved blocking review comments remain in the diff being
   released — cross-check against the `code-review-checklist` skill's output if a review was
   run.
4. If the release includes a DB migration, confirm it's backward-compatible with the
   currently-running code (see `api-design.mdc`, `ci-cd.mdc` §5).
5. Confirm required config/secrets exist and are validated for the **target environment**
   specifically — not just "it worked in staging" (see `configurability.mdc` §2, §6). A
   missing env var is one of the most common deploy-time failures and is cheap to catch here.
6. Confirm the rollback path for this release is actually known *before* deploying, not
   something to figure out after something breaks (see `ci-cd.mdc` §5).
7. Confirm the target environment (staging vs. production) explicitly with the user before
   running anything — never assume production, and never infer it from vague phrasing like
   "ship it."

## Staging deploy

1. Tag or merge to the staging branch per this repo's convention (check `project-scope.mdc`
   for the actual branch/environment names — don't assume `staging`/`develop` naming).
2. Run the deploy command/pipeline for staging.
3. Run post-deploy smoke checks: key user flows, health endpoint, error rate in logs for the
   first few minutes.
4. Report back concretely: what was deployed (version/SHA), what was checked, and the result.
5. Note the exact build artifact used (image tag, build ID) — this same artifact, not a
   rebuild, is what gets promoted to production later (see `ci-cd.mdc` §6 on reproducible,
   build-once-deploy-everywhere artifacts).

## Production deploy

1. Require explicit human confirmation naming "production" specifically — this is a guardrail
   per `guardrails.mdc` §1, not optional ceremony. Do not proceed on an ambiguous "go ahead."
2. Confirm the artifact being promoted is the **same one** that passed staging smoke checks —
   never rebuild from source for production "just to be safe"; that reintroduces the exact
   non-reproducibility risk `ci-cd.mdc` §6 exists to prevent.
3. Confirm any required deploy gate has actually passed (manual approval, staging soak time,
   passing E2E suite) per `ci-cd.mdc` §4 — don't skip the gate because the deploy is urgent.
4. Prefer a gradual rollout (canary/blue-green/percentage-based) if the pipeline supports it,
   per `ci-cd.mdc` §5, especially for anything higher-risk than a routine change.
5. Monitor error rates / key metrics immediately after deploy. Have the rollback command ready
   *before* starting, not looked up after something breaks.
6. Update the changelog / release notes and tag the release (`vX.Y.Z`) after a successful
   deploy, not before — a tag on an unverified deploy is misleading.

## Rollback

1. Identify the last known-good version/SHA.
2. Run the rollback path documented for this environment (revert deploy, redeploy previous
   artifact — see `ci-cd.mdc` §6 on build-once-deploy-everywhere for why this should be fast
   and not require a fresh build).
3. If the release included a DB migration, confirm the rollback doesn't require an
   incompatible schema change — this is exactly why migrations must stay backward-compatible
   per the pre-flight check above; if that wasn't honored, say so explicitly, since rollback
   may not be a clean revert.
4. Confirm metrics/health return to baseline after rollback — don't consider it complete just
   because the rollback command exited successfully.
5. File a follow-up ticket for root-causing the failure (see `debugging.mdc`) — a rollback is
   a mitigation, not a fix, and shouldn't be treated as closing the incident.

## Guardrails — never do these silently

- Never deploy to production without the explicit, named confirmation required above.
- Never skip a required CI check, deploy gate, or environment promotion step to move faster —
  flag the request and confirm before proceeding, same posture as `security.mdc` §10 and
  `ci-cd.mdc` §7.
- Never treat a successful deploy *command* as equivalent to a healthy deploy — always run
  post-deploy verification before reporting success.
- Never rebuild an artifact for production that differs from what was verified in staging.

## Output format

Always report deploys concretely, never vaguely:

```markdown
**Deployed to staging**
- Version: v2.4.0 (a1b2c3d)
- Migrations: 1 applied (add_index_orders_created_at — backward-compatible)
- Smoke checks: ✅ login, ✅ checkout flow, ✅ /health returns 200
- Next: awaiting manual QA sign-off before production
```

```markdown
**Rolled back production**
- From: v2.4.0 (a1b2c3d) → To: v2.3.1 (f9e8d7c)
- Reason: elevated 500 rate on /checkout (spiked to 12% at 14:02 UTC)
- Health: error rate returned to baseline (~0.1%) within 3 minutes of rollback
- Follow-up: incident ticket #482 filed for root-causing the checkout failure
```