# Development workflow

[Release pipeline](delivery.md#release-pipeline) · [Operator runbook](runbook.md)

Create an issue and branch from the current target. For example, for issue #3 run

```powershell
git switch release_dev
git pull --ff-only origin release_dev
git switch -c chore/3-branch-governance
```

Use `type/number-short-description` with a positive issue number, lowercase ASCII letters, digits and single hyphens. CI checks the format only. Link the issue in the PR.

| Source | Target | Purpose |
| --- | --- | --- |
| `feature/*`, `bugfix/*`, `chore/*`, `refactor/*`, `docs/*`, `test/*` | `release_dev` | Normal changes |
| `release_dev` | `release_sit` | Integration testing |
| `release_sit` | `release_stg` | Acceptance testing |
| `release_stg` | `release_prod` | Production candidate |
| `hotfix/*` | `release_prod` | Emergency fix branched from production |

Only same-repository PRs can promote releases, back-merge or submit hotfixes. After a hotfix, open successive PRs from PROD to STG, STG to SIT and SIT to DEV. Link the fix and review the full diff at every step. CI checks adjacency, so reviewers must confirm the reason for each reverse merge.

## Review and promote

1. Run `python -m unittest discover -s checks -p test_branch_rules.py -v` and follow [application verification](verification.md).
2. Push the topic branch and open a PR. Review changes to workflows and validation code carefully because the PR can change its own checks.
3. Wait for **Validate Branch Rules** and **Application Integration Tests**. Retargeting a PR reruns validation. A manual CI run tests the rules and application without validating a PR direction.
4. Squash topic branches. Use **Create a merge commit** between release branches to preserve shared history. Keep all four release branches after merging.
5. With `GHCR_ENABLED=true`, check the [release manifest](deployment.md#release-manifests) after each promotion. DEV, SIT and STG publish prereleases on push. Run PROD manually on `release_prod` with `DEPLOY-PROD` to publish a full release. No workflow connects to the server.

## Repository settings

After the checks have run and the workflows are present on all four branches, configure [branch protection](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches) where available. Require pull requests and select both checks by their displayed names. Include administrators if appropriate. Keep merge commits enabled and automatic head branch deletion disabled for the long-lived branches.

Without enforced settings, a failed check signals a problem but direct pushes and merges may still be possible. Publish templates on the default branch.
