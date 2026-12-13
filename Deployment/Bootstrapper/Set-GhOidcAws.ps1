<#
.SYNOPSIS
    Sets up GitHub Actions OIDC trust to an AWS account and stores the role ARN as a GitHub variable.

.DESCRIPTION
    AWS side:
      - IAM OIDC identity provider for token.actions.githubusercontent.com (created if missing)
      - IAM role whose trust policy accepts only this repo's jobs in the listed GitHub environments
      - Managed policies attached to the role (default: AmazonS3FullAccess)

    GitHub side (repo level):
      - GitHub environments created (dev, prod by default)
      - Repo variable AWS_ROLE_ARN (read by .github/workflows/s3_delpoy.yaml)

    Token subject the trust policy matches (default GitHub subject format):
      repo:<owner>/<repo>:environment:<env>

    Re-running is safe: every step checks or overwrites.

.EXAMPLE
    ./Set-GhOidcAws.ps1 -GhOwner akumarkk -GhRepo AzureDemos
#>
param(
    [Parameter(Mandatory = $true)] [string]$GhOwner,
    [Parameter(Mandatory = $true)] [string]$GhRepo,

    [string[]]$GhEnvs = @("dev", "prod"),                     # empty = trust any ref/job in the repo (repo:<o>/<r>:*)
    [string]$RoleName = "GitHubActionsTerraformRole",
    [string[]]$PolicyArns = @("arn:aws:iam::aws:policy/AmazonS3FullAccess"),
    [int]$MaxSessionSeconds = 3600,
    [string]$AwsProfile = ""                                  # "" = default credentials
)

$ErrorActionPreference = "Stop"

function Assert-Success {
    param([Parameter(Mandatory = $true)][string]$Step)
    if ($LASTEXITCODE -ne 0) { throw "Failed: $Step (exit code $LASTEXITCODE)" }
}

$awsArgs = @()
if ($AwsProfile) { $awsArgs = @("--profile", $AwsProfile) }

$Repo     = "$GhOwner/$GhRepo"
$Issuer   = "token.actions.githubusercontent.com"
$Audience = "sts.amazonaws.com"

# ---------------------------------------------------------------------------
# 1. Pre-flight
# ---------------------------------------------------------------------------
gh auth status | Out-Null
Assert-Success "gh auth status (run 'gh auth login')"

$AccountId = (aws sts get-caller-identity @awsArgs --query Account --output text).Trim()
Assert-Success "aws sts get-caller-identity (run 'aws login' / 'aws sso login')"
Write-Host "AWS account: $AccountId"

$ProviderArn = "arn:aws:iam::${AccountId}:oidc-provider/$Issuer"

# ---------------------------------------------------------------------------
# 2. OIDC identity provider (one per account)
# ---------------------------------------------------------------------------
$null = aws iam get-open-id-connect-provider @awsArgs --open-id-connect-provider-arn $ProviderArn 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Creating OIDC provider '$Issuer'..."
    # AWS validates GitHub's cert through its own trusted CAs; the thumbprint is required by older CLIs only.
    aws iam create-open-id-connect-provider @awsArgs `
        --url "https://$Issuer" `
        --client-id-list $Audience `
        --thumbprint-list "6938fd4d98bab03faadb97b34396831e3780aea1" | Out-Null
    Assert-Success "create OIDC provider"
}
else {
    $clients = aws iam get-open-id-connect-provider @awsArgs --open-id-connect-provider-arn $ProviderArn `
        --query ClientIDList --output json | ConvertFrom-Json
    if ($clients -notcontains $Audience) {
        aws iam add-client-id-to-open-id-connect-provider @awsArgs `
            --open-id-connect-provider-arn $ProviderArn --client-id $Audience
        Assert-Success "add audience $Audience to OIDC provider"
    }
    Write-Host "OIDC provider '$Issuer' already exists."
}

# ---------------------------------------------------------------------------
# 3. Role + trust policy
# ---------------------------------------------------------------------------
if ($GhEnvs) {
    $subjects = @($GhEnvs | ForEach-Object { "repo:${Repo}:environment:$_" })
    $subCondition = @{ StringEquals = @{ "${Issuer}:sub" = $subjects } }
}
else {
    $subjects = @("repo:${Repo}:*")
    $subCondition = @{ StringLike = @{ "${Issuer}:sub" = $subjects } }
}

$condition = @{ StringEquals = @{ "${Issuer}:aud" = $Audience } }
foreach ($op in $subCondition.Keys) {
    if ($condition.ContainsKey($op)) { $condition[$op] += $subCondition[$op] }
    else { $condition[$op] = $subCondition[$op] }
}

$trust = @{
    Version   = "2012-10-17"
    Statement = @(@{
        Effect    = "Allow"
        Principal = @{ Federated = $ProviderArn }
        Action    = "sts:AssumeRoleWithWebIdentity"
        Condition = $condition
    })
}
# Written to a temp file: passing JSON inline through the Windows command line mangles the quotes.
$trustFile = New-TemporaryFile
$trust | ConvertTo-Json -Depth 10 | Set-Content -Path $trustFile -Encoding ascii

try {
    $null = aws iam get-role @awsArgs --role-name $RoleName 2>$null
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Creating role '$RoleName'..."
        aws iam create-role @awsArgs --role-name $RoleName `
            --assume-role-policy-document "file://$trustFile" `
            --max-session-duration $MaxSessionSeconds `
            --description "GitHub Actions OIDC for $Repo" | Out-Null
        Assert-Success "create role $RoleName"
    }
    else {
        aws iam update-assume-role-policy @awsArgs --role-name $RoleName --policy-document "file://$trustFile"
        Assert-Success "update trust policy on $RoleName"
        Write-Host "Role '$RoleName' exists; trust policy updated."
    }
}
finally { Remove-Item $trustFile -ErrorAction SilentlyContinue }

$RoleArn = (aws iam get-role @awsArgs --role-name $RoleName --query Role.Arn --output text).Trim()
Assert-Success "read role ARN"

# ---------------------------------------------------------------------------
# 4. Permissions
# ---------------------------------------------------------------------------
$attached = @(aws iam list-attached-role-policies @awsArgs --role-name $RoleName `
    --query "AttachedPolicies[].PolicyArn" --output json | ConvertFrom-Json)
Assert-Success "list attached policies"
foreach ($p in $PolicyArns) {
    if ($attached -contains $p) { Write-Host "Policy already attached: $p"; continue }
    aws iam attach-role-policy @awsArgs --role-name $RoleName --policy-arn $p
    Assert-Success "attach $p"
    Write-Host "Attached policy: $p"
}

# ---------------------------------------------------------------------------
# 5. GitHub: environments + AWS_ROLE_ARN variable
# ---------------------------------------------------------------------------
foreach ($e in $GhEnvs) {
    gh api --method PUT "repos/$Repo/environments/$e" --silent
    Assert-Success "create environment '$e' in $Repo"
    Write-Host "Environment '$e' ready in $Repo."
}

gh variable set AWS_ROLE_ARN --repo $Repo --body $RoleArn | Out-Null
Assert-Success "set repo variable AWS_ROLE_ARN"

Write-Host ""
Write-Host "Role ARN      : $RoleArn"
Write-Host "Trusted subs  : $($subjects -join ', ')"
Write-Host "Policies      : $($PolicyArns -join ', ')"
Write-Host "Repo variable : AWS_ROLE_ARN set on $Repo"
