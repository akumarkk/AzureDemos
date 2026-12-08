param(
    [Parameter(Mandatory = $true)] [string]$SubscriptionId,   # name or GUID
    [Parameter(Mandatory = $true)] [string]$ResourceGroup,    # RG holding the managed identity
    [Parameter(Mandatory = $true)] [string]$StateRg,
    [Parameter(Mandatory = $true)] [string]$StateSa,
    [Parameter(Mandatory = $true)] [string]$GhOrg,
    [Parameter(Mandatory = $true)] [string]$GhRepo,

    [string]$StateContainer = "tfstate",
    [string]$GhEnv = "dev",                                   # "" = repo-level instead of environment-level
    [string]$IdentityName = "craft-ak-gh-oidc-tf-deploy"
)

$ErrorActionPreference = "Stop"

function Assert-Success {
    param([Parameter(Mandatory = $true)][string]$Step)
    if ($LASTEXITCODE -ne 0) { throw "Failed: $Step (exit code $LASTEXITCODE)" }
}

$Repo = "$GhOrg/$GhRepo"

# 1. Tools signed in?
gh auth status | Out-Null
Assert-Success "gh auth status (run 'gh auth login')"
az account set --subscription $SubscriptionId
Assert-Success "az account set $SubscriptionId"

# 2. Read values from Azure
$SubscriptionGuid = (az account show --query id -o tsv).Trim()
$TenantId         = (az account show --query tenantId -o tsv).Trim()
$ClientId         = (az identity show --name $IdentityName --resource-group $ResourceGroup --query clientId -o tsv).Trim()
Assert-Success "read identity $IdentityName"
if ([string]::IsNullOrWhiteSpace($ClientId)) { throw "Identity '$IdentityName' not found in '$ResourceGroup'. Run MI-OIDCSetup.ps1 first." }

# 3. Make sure the GitHub environment exists (PUT is idempotent)
$scopeArgs = @()
if ($GhEnv) {
    gh api --method PUT "repos/$Repo/environments/$GhEnv" --silent
    Assert-Success "create/update GitHub environment '$GhEnv'"
    $scopeArgs = @("--env", $GhEnv)
}
$scopeLabel = if ($GhEnv) { "environment '$GhEnv'" } else { "repository" }

# 4. Variables (set overwrites, so re-running is safe)
$vars = [ordered]@{
    AZURE_CLIENT_ID       = $ClientId
    AZURE_TENANT_ID       = $TenantId
    AZURE_SUBSCRIPTION_ID = $SubscriptionGuid
    TF_STATE_RG           = $StateRg
    TF_STATE_SA           = $StateSa
    TF_STATE_CONTAINER    = $StateContainer
}
foreach ($name in $vars.Keys) {
    gh variable set $name --repo $Repo @scopeArgs --body $vars[$name] | Out-Null
    Assert-Success "set variable $name"
    Write-Host "Set variable $name on $scopeLabel."
}

# 5. Secret: from $env:PG_ADMIN_PASSWORD, else prompt (input hidden).
#    Piped via stdin so the value never appears on a command line.
$pw = $env:PG_ADMIN_PASSWORD
if ([string]::IsNullOrEmpty($pw)) {
    $secure = Read-Host -AsSecureString "Postgres admin password (Enter to keep the existing secret)"
    $pw = [System.Net.NetworkCredential]::new("", $secure).Password
}
if ([string]::IsNullOrEmpty($pw)) {
    Write-Host "No password entered; PG_ADMIN_PASSWORD left unchanged."
}
else {
    $pw | gh secret set PG_ADMIN_PASSWORD --repo $Repo @scopeArgs
    Assert-Success "set secret PG_ADMIN_PASSWORD"
    Write-Host "Set secret PG_ADMIN_PASSWORD on $scopeLabel."
}
$pw = $null