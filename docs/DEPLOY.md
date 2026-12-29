# Deployment

## Offline proof

From the repository root run `python proof/check_deployment.py --local` with
`TABLE_NAME` unset. This calls the Python handler directly. The over-limit invoice
without a receipt should go to the approval queue and the clean purchase should
be eligible for automatic approval. The script prints `LOCAL PROOF: PASS` and
exits with status zero if both decisions match. CI runs this check on pushes to
main and on pull requests.

The [200-case rules dashboard](https://phatcobra.github.io/spend-ops-control-tower/)
is a static page. It requires no AWS services. The separate 240-case model
comparison has a [saved report](../eval/messy/final.json).

## Optional AWS deployment

**No live deployment has been verified.** Pushing code does not start the
[AWS workflow](../.github/workflows/deploy.yml). Leave it unconfigured for local
development. A manual deployment creates cloud resources that can incur charges,
including scheduled invocations. Review [the template](../template.yaml) and
the target account before proceeding.

1. Configure a GitHub environment named `production` restricted to `main`.
   Require a reviewer where available. Configure the AWS deployment role for
   GitHub OIDC with trust limited to this repository's production environment.
   The environment subject differs from a branch-only subject.
2. Store the deployment role ARN in the environment secret
   `AWS_DEPLOY_ROLE_ARN` and a separate, pre-provisioned Lambda execution role
   ARN in `AWS_LAMBDA_RUNTIME_ROLE_ARN`. The deployment role must be able to
   deploy this stack and pass the execution role. The execution role needs
   access to the function logs and evidence table. Keep account identifiers
   and credentials out of issues, commits and public logs.
3. Set the `AWS_REGION` environment variable in GitHub Actions if the default
   `us-east-2` is unsuitable. Review the fixed resource names and check for an
   existing stack. The workflow applies changes without another confirmation.
4. When authorized, manually run **Deploy (AWS, OIDC)** on `main`. Missing role
   configuration stops the workflow before cloud authentication. The job tests
   the code, runs SAM and calls the live proof with two synthetic purchases.
   Look for `LIVE PROOF: PASS`. This checks intake decisions only. Verify
   scheduling, evidence writes and alerts separately.

After a temporary test, review the deployed resources and remove the test stack
and any retained artifacts you no longer need.
