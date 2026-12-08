<#
.SYNOPSIS
  Local counterpart of Set-GhOidcVars.ps1: sets the azuredb-postgres-spiceapi workflow's
  variables and secret as environment variables in the current PowerShell session,
  authenticated with your az login instead of OIDC.

  Dot-source it so the variables stay in your session:
    . ./Deployment/Bootstrapper/Set-LocalTfVars.ps1 -SubscriptionId <sub> -StateRg <rg> -StateSa <sa>
  Remove them again:
    . ./Deployment/Bootstrapper/Set-LocalTfVars.ps1 -Clear
#>
param(
    [Parameter(Mandatory = $true, ParameterSetName = 'Set')] [string]$SubscriptionId,   # name or GUID
    [Parameter(Mandatory = $true, ParameterSetName = 'Set')] [string]$StateRg,
    [Parameter(Mandatory = $true, ParameterSetName = 'Set')] [string]$StateSa,
    [Parameter(ParameterSetName = 'Set')] [string]$StateContainer = "tfstate",

    [Parameter(Mandatory = $true, ParameterSetName = 'Clear')] [switch]$Clear
)

$ErrorActionPreference = "Stop"

$names = 'ARM_USE_OIDC', 'ARM_USE_CLI', 'ARM_CLIENT_ID', 'ARM_TENANT_ID', 'ARM_SUBSCRIPTION_ID',
         'ARM_RESOURCE_PROVIDER_REGISTRATIONS', 'AZURE_TENANT_ID', 'AZURE_SUBSCRIPTION_ID',
         'TF_STATE_RG', 'TF_STATE_SA', 'TF_STATE_CONTAINER', 'TF_VAR_administrator_password'

if ($MyInvocation.InvocationName -ne '.') {
    Write-Warning "Not dot-sourced: variables will be gone when this script exits. Run it as '. $($MyInvocation.InvocationName) ...'"
}

if ($Clear) {
    foreach ($n in $names) { Remove-Item "env:$n" -ErrorAction SilentlyContinue }
    Write-Host "Cleared local Terraform variables."
    return
}

function Assert-Success {
    param([Parameter(Mandatory = $true)][string]$Step)
    if ($LASTEXITCODE -ne 0) { throw "Failed: $Step (exit code $LASTEXITCODE)" }
}

# 1. Signed in to Azure?
az account set --subscription $SubscriptionId
Assert-Success "az account set $SubscriptionId (run 'az login')"

# 2. Read values from Azure
$SubscriptionGuid = (az account show --query id -o tsv).Trim()
$TenantId         = (az account show --query tenantId -o tsv).Trim()

# 3. Variables: same names as the workflow, but Azure CLI auth instead of OIDC.
#    ARM_CLIENT_ID is cleared so the provider doesn't try to use the CI identity.
$vars = [ordered]@{
    ARM_USE_OIDC                        = 'false'
    ARM_USE_CLI                         = 'true'
    ARM_TENANT_ID                       = $TenantId
    ARM_SUBSCRIPTION_ID                 = $SubscriptionGuid
    ARM_RESOURCE_PROVIDER_REGISTRATIONS = 'none'
    AZURE_TENANT_ID                     = $TenantId
    AZURE_SUBSCRIPTION_ID               = $SubscriptionGuid
    TF_STATE_RG                         = $StateRg
    TF_STATE_SA                         = $StateSa
    TF_STATE_CONTAINER                  = $StateContainer
}
Remove-Item env:ARM_CLIENT_ID -ErrorAction SilentlyContinue
foreach ($name in $vars.Keys) {
    Set-Item "env:$name" $vars[$name]
    Write-Host "Set `$env:$name"
}

# 4. Secret: from $env:PG_ADMIN_PASSWORD, else prompt (input hidden).
$pw = $env:PG_ADMIN_PASSWORD
if ([string]::IsNullOrEmpty($pw)) {
    $secure = Read-Host -AsSecureString "Postgres admin password (Enter to keep the current value)"
    $pw = [System.Net.NetworkCredential]::new("", $secure).Password
}
if ([string]::IsNullOrEmpty($pw)) {
    Write-Host "No password entered; TF_VAR_administrator_password left unchanged."
}
else {
    $env:TF_VAR_administrator_password = $pw
    Write-Host "Set `$env:TF_VAR_administrator_password"
}
$pw = $null

# 5. Commands to run next (same as the workflow)
Write-Host @"

Run from Deployment/Terraform/infra/stacks/postgres:

  terraform fmt -check -recursive ../../
  terraform init -input=false -reconfigure ``
    -backend-config="resource_group_name=`$env:TF_STATE_RG" ``
    -backend-config="storage_account_name=`$env:TF_STATE_SA" ``
    -backend-config="container_name=`$env:TF_STATE_CONTAINER" ``
    -backend-config="key=postgres/dev.tfstate" ``
    -backend-config="use_azuread_auth=true"
  terraform validate
  terraform plan -input=false -var-file=envs/dev.tfvars -out=tfplan
  terraform apply -input=false tfplan

Or run ./Deployment/Bootstrapper/Invoke-LocalTf.ps1, which picks these values up.
"@