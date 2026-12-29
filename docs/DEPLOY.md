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
3. Supply three more environment secrets for the target region.

   | GitHub environment secret | Required value |
   |---|---|
   | `AWS_EVIDENCE_KEY_ARN` | ARN of an existing symmetric customer-managed KMS key for the table, log group and Lambda configuration |
   | `AWS_PRIVATE_SUBNET_IDS` | Comma-separated private subnet IDs without spaces, preferably in two availability zones |
   | `AWS_INTAKE_SECURITY_GROUP_ID` | Security group in that VPC allowing required outbound traffic to DynamoDB |

   Verify key permissions for each service and the deployment and runtime roles.
   Include the regional CloudWatch Logs service in the key policy. Ensure the
   Lambda role can manage its network interfaces and reach the table via a
   [DynamoDB gateway endpoint](https://docs.aws.amazon.com/vpc/latest/privatelink/vpc-endpoints-ddb.html)
   or another approved route. The stack references these resources without
   creating them. Review the [Lambda VPC requirements](https://docs.aws.amazon.com/lambda/latest/dg/configuration-vpc.html).
   The table enables point-in-time recovery. Budget for backups and KMS usage.
4. Set the `AWS_REGION` environment variable in GitHub Actions if the default
   `us-east-2` is unsuitable. Review the fixed resource names and check for an
   existing stack. The workflow applies changes without another confirmation.
5. When authorized, manually run **Deploy (AWS, OIDC)** on `main`. Missing
   configuration stops the workflow before cloud authentication. The job tests
   the code, stages only tracked Python sources in `.lambda/spendops/` with
   `git archive`, runs SAM and calls the live proof with two synthetic purchases.
   The manual job uses the locked `deploy` extra for the AWS SDK. The live proof
   reads the response in memory. It accepts a function name and region and makes
   a single synchronous invocation with retries disabled.
   Look for `LIVE PROOF: PASS`. This checks intake decisions only. Verify
   scheduling, evidence writes and alerts separately.

After a temporary test, review the deployed resources and remove the test stack
and any retained artifacts you no longer need.
