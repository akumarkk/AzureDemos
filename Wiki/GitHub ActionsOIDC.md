# GitHub Actions OIDC with AWS IAM

**Account:** `<accounno>` (`anikris`)  
**OIDC Provider / Issuer URL:** `https://token.actions.githubusercontent.com`  
**OIDC Provider ARN:** `arn:aws:iam::<accounno>:oidc-provider/token.actions.githubusercontent.com`  
**Audience (`aud`):** `sts.amazonaws.com`  
**Active IAM Role:** `GitHubActionsTerraformRole` (`arn:aws:iam::<accounno>:role/GitHubActionsTerraformRole`)  
**Target Repo / Context:** `akumarkk/AzureDemos`

---

## How the Authentication Flow Works

1. **GitHub Actions requests an OIDC JWT token** from `https://token.actions.githubusercontent.com` (requires `permissions: id-token: write` in the workflow).
2. **GitHub sends `AssumeRoleWithWebIdentity` (`POST`) to AWS STS** (`sts.amazonaws.com` or regional STS endpoint) with the signed token (`WebIdentityToken`).
3. **AWS STS evaluates the IAM Role's Trust Policy** against:
   - **Issuer (`Principal.Federated`):** `arn:aws:iam::<accounno>:oidc-provider/token.actions.githubusercontent.com`
   - **Audience (`aud`):** `sts.amazonaws.com`
   - **Subject (`sub`):** Repository / branch / environment match (e.g., `repo:akumarkk/AzureDemos:*`)
4. **AWS STS returns temporary credentials** (`AccessKeyId`, `SecretAccessKey`, `SessionToken`) for the `Maximum session duration` (currently `1 hour`).
5. **Terraform / AWS CLI signs API calls with SigV4** (`GET`, `PUT`, `POST`, `DELETE`) using the temporary session token and the permissions attached to the IAM Role.

---

## Key IAM Concepts & Gotchas

- **OIDC Provider vs. IAM Role:**
  - The **OIDC Identity Provider** registers GitHub's issuer URL and audience in AWS IAM. It does **not** hold permissions policies or the repository `sub` filter.
  - The **IAM Role** holds both the **Trust relationships** policy (who can assume the role—including `sub` and `aud`) and the **Permissions** policies (what AWS actions the workflow can perform).
- **Where `sub` / Repo Filtering Lives:**
  - Configured on the **IAM Role** under **Trust relationships** $\rightarrow$ **Edit trust policy**, not on the Identity Provider page.
- **IAM User (`ai-engr`) vs. GitHub Actions Role:**
  - GitHub Actions uses a **Web identity** IAM Role—not IAM user access keys.
  - Only attach IAM permissions to an IAM user (like `ai-engr`) if that user/script itself runs CLI/Terraform commands to create/manage OIDC providers or roles (using `iam:*OpenIDConnectProvider*` and role management actions; note that `iam:ListOpenIDConnectProviders` requires `"Resource": "*"`).
- **Existing Roles Found in IAM:**
  - `GitHubActionsTerraformRole` (currently has `AmazonS3FullAccess` attached; description references `akumarkk/AzureDemos`).
  - `GhAction` (also configured with `token.actions.githubusercontent.com`).

---

## GitHub Actions Workflow Template

```yaml
name: AWS OIDC Deploy

on:
  workflow_dispatch:
  push:
    branches:
      - main

permissions:
  id-token: write
  contents: read

jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout code
        uses: actions/checkout@v4

      - name: Configure AWS Credentials
        uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: arn:aws:iam::<accounno>:role/GitHubActionsTerraformRole
          aws-region: us-west-2

      - name: Verify AWS Identity
        run: aws sts get-caller-identity
```