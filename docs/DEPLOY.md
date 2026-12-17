# Deploy notes

## Status (2026-12-17)

Deploy-ready, **not live**. Verified blockers:

1. Direct deploy from this VM: the stored AWS credentials are rejected —
   `aws sts get-caller-identity` returns `InvalidClientTokenId: The
   security token included in the request is invalid.`
2. GitHub OIDC path: `.github/workflows/deploy.yml` assumes
   `arn:aws:iam::660838763909:role/aws-operations-poc-github-deploy-role`,
   the role provisioned for `phatcobra/aws-operations-poc`. Its trust
   policy's subject claim is scoped to that repository; it must be extended
   to `repo:phatcobra/spend-ops-control-tower:ref:refs/heads/main` (and the
   `production` environment subject) before AssumeRoleWithWebIdentity will
   succeed for this repo. The Lambda runtime role parameter likewise needs
   its resource scope confirmed for the new function/table names.

## To deploy once the trust is extended

1. Run the **Deploy (AWS, OIDC)** workflow manually from GitHub Actions, or
   locally with valid credentials:
   `sam build && sam deploy --stack-name spend-ops-control-tower --region us-east-2 --resolve-s3 --capabilities CAPABILITY_IAM --parameter-overrides LambdaRuntimeRoleArn=<runtime role arn>`
2. Verify: `python proof/check_deployment.py --live --region us-east-2`
   — expected output ends with `LIVE PROOF: PASS`.

## What is proven without AWS

`python proof/check_deployment.py --local` executes the same
`spendops.lambda_handler.handler` the Lambda runs, with one flagged record
(over-limit + missing receipt → approval queue) and one clean record
(auto-approve eligible), and prints PASS/FAIL. CI runs it on every push.
