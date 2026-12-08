<#
.SYNOPSIS
  Run a Terraform stack locally with the same settings as the
  azuredb-postgres-spiceapi workflow, authenticated as you (az login) instead of OIDC.
.EXAMPLE
  ./Invoke-LocalTf.ps1                  # fmt, init, validate, plan
  ./Invoke-LocalTf.ps1 -Action plan     # plan only (after init)
  ./Invoke-LocalTf.ps1 -Action apply    # apply the saved tfplan
#>
[CmdletBinding()]
param(
    [ValidateSet('all', 'fmt', 'init', 'validate', 'plan', 'apply')]
    [string]$Action = 'all',
    [string]$StackDir = (Join-Path $PSScriptRoot '..\Terraform\infra\stacks\postgres'),
    [string]$Environment = 'dev',
    [string]$VarFile = 'envs/dev.tfvars',
    [string]$StateKey = 'postgres/dev.tfstate'
)
$ErrorActionPreference = 'Stop'

# Non-secret values: use $env:<NAME> if set, else read the GitHub variable (environment first, then repo).
function Get-ConfigValue([string]$Name) {
    $v = [Environment]::GetEnvironmentVariable($Name)
    if (-not $v) { $v = gh variable get $Name --env $Environment 2>$null }
    if (-not $v) { $v = gh variable get $Name 2>$null }
    if (-not $v) { throw "Value for $Name not found. Set `$env:$Name or the GitHub variable." }
    "$v".Trim()
}

function Invoke-Terraform {
    Write-Host "`n> terraform $($args -join ' ')" -ForegroundColor Cyan
    terraform @args
    if ($LASTEXITCODE -ne 0) { throw "terraform $($args[0]) failed (exit $LASTEXITCODE)" }
}

# Env vars this script sets; the originals are restored on exit.
$managed = 'ARM_USE_OIDC', 'ARM_USE_CLI', 'ARM_CLIENT_ID', 'ARM_TENANT_ID', 'ARM_SUBSCRIPTION_ID',
           'ARM_RESOURCE_PROVIDER_REGISTRATIONS', 'TF_VAR_administrator_password'
$saved = @{}
foreach ($n in $managed) { $saved[$n] = [Environment]::GetEnvironmentVariable($n) }

Push-Location (Resolve-Path $StackDir)
try {
    az account show --only-show-errors | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Not signed in to Azure. Run 'az login' first." }

    # Local auth: Azure CLI, not OIDC. ARM_CLIENT_ID is cleared so the provider doesn't try the CI identity.
    $env:ARM_USE_OIDC = 'false'
    $env:ARM_USE_CLI = 'true'
    $env:ARM_CLIENT_ID = $null
    $env:ARM_TENANT_ID = Get-ConfigValue 'AZURE_TENANT_ID'
    $env:ARM_SUBSCRIPTION_ID = Get-ConfigValue 'AZURE_SUBSCRIPTION_ID'
    $env:ARM_RESOURCE_PROVIDER_REGISTRATIONS = 'none'

    $steps = if ($Action -eq 'all') { 'fmt', 'init', 'validate', 'plan' } else { , $Action }

    foreach ($step in $steps) {
        switch ($step) {
            'fmt' { Invoke-Terraform fmt -check -recursive -diff ../../ }
            'init' {
                Invoke-Terraform init -input=false -reconfigure `
                    "-backend-config=resource_group_name=$(Get-ConfigValue 'TF_STATE_RG')" `
                    "-backend-config=storage_account_name=$(Get-ConfigValue 'TF_STATE_SA')" `
                    "-backend-config=container_name=$(Get-ConfigValue 'TF_STATE_CONTAINER')" `
                    "-backend-config=key=$StateKey" `
                    "-backend-config=use_azuread_auth=true"
            }
            'validate' { Invoke-Terraform validate }
            'plan' {
                if (-not $saved['TF_VAR_administrator_password']) {
                    $secure = Read-Host 'PostgreSQL admin password (PG_ADMIN_PASSWORD)' -AsSecureString
                    $env:TF_VAR_administrator_password = [System.Net.NetworkCredential]::new('', $secure).Password
                }
                Invoke-Terraform plan -input=false "-var-file=$VarFile" -out=tfplan
            }
            'apply' {
                if (-not (Test-Path tfplan)) { throw "No tfplan found. Run with -Action plan first." }
                $ok = Read-Host "Apply tfplan to '$Environment'? Type 'yes' to continue"
                if ($ok -ne 'yes') { Write-Host 'Apply cancelled.'; return }
                Invoke-Terraform apply -input=false tfplan
            }
        }
    }
}
finally {
    foreach ($n in $managed) { [Environment]::SetEnvironmentVariable($n, $saved[$n]) }
    Pop-Location
}