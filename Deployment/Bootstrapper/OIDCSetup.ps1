param(
  [Parameter(Mandatory = $true)]
  [string]$SubscriptionId,

  [Parameter(Mandatory = $true)]
  [string]$ResourceGroup,

  [Parameter(Mandatory = $true)]
  [string]$StateRg,

  [Parameter(Mandatory = $true)]
  [string]$StateSa,

  [Parameter(Mandatory = $true)]
  [string]$GhOrg,

  [Parameter(Mandatory = $true)]
  [string]$GhRepo,

  [string]$GhEnv = "dev",
  [string]$AppName = "gh-oidc-tf-deploy"
)

function Ensure-TfStateStorage {
  param(
    [Parameter(Mandatory = $true)]
    [string]$ResourceGroupName,

    [Parameter(Mandatory = $true)]
    [string]$StorageAccountName,

    [Parameter(Mandatory = $true)]
    [string]$ContainerName,

    [Parameter(Mandatory = $true)]
    [string]$Region
  )

  $null = az group show --name $ResourceGroupName 2>$null
  if ($LASTEXITCODE -ne 0) {
    Write-Host "Creating state resource group '$ResourceGroupName' in '$Region'..."
    az group create --name $ResourceGroupName --location $Region | Out-Null
  }

  $null = az storage account show --name $StorageAccountName --resource-group $ResourceGroupName 2>$null
  if ($LASTEXITCODE -ne 0) {
    Write-Host "Creating state storage account '$StorageAccountName'..."
    az storage account create `
      --name $StorageAccountName `
      --resource-group $ResourceGroupName `
      --location $Region `
      --sku Standard_LRS `
      --min-tls-version TLS1_2 `
      --allow-blob-public-access false | Out-Null
  }

  $null = az storage container show `
    --name $ContainerName `
    --account-name $StorageAccountName `
    --auth-mode login 2>$null
  if ($LASTEXITCODE -ne 0) {
    Write-Host "Creating blob container '$ContainerName' in '$StorageAccountName'..."
    az storage container create `
      --name $ContainerName `
      --account-name $StorageAccountName `
      --auth-mode login | Out-Null
  }

  return (az storage account show `
    --name $StorageAccountName `
    --resource-group $ResourceGroupName `
    --query id -o tsv)
}

$ErrorActionPreference = "Stop"

# 1. Sign in and select subscription
az login | Out-Null
az account set --subscription $SubscriptionId
$TenantId = az account show --query tenantId -o tsv

# 2. Create Entra ID App Registration and Service Principal
$ClientId = az ad app create --display-name $AppName --query appId -o tsv
az ad sp create --id $ClientId | Out-Null
$SpObjectId = az ad sp show --id $ClientId --query id -o tsv

# 3. Assign Azure RBAC roles
az role assignment create `
  --assignee-object-id $SpObjectId `
  --assignee-principal-type ServicePrincipal `
  --role "Contributor" `
  --scope "/subscriptions/$SubscriptionId/resourceGroups/$ResourceGroup" | Out-Null

#3.1. Ensure state storage exists and assign Storage Blob Data Contributor
$StateSaId = Ensure-TfStateStorage `
  -ResourceGroupName $StateRg `
  -StorageAccountName $StateSa `
  -ContainerName $StateContainer `
  -Region $Location

$StateSaId = az storage account show `
  --name $StateSa `
  --resource-group $StateRg `
  --query id -o tsv

az role assignment create `
  --assignee-object-id $SpObjectId `
  --assignee-principal-type ServicePrincipal `
  --role "Storage Blob Data Contributor" `
  --scope $StateSaId | Out-Null

# 4. Create federated identity credential
$ficJson = @{
  name        = "github-$GhRepo-env-$GhEnv"
  issuer      = "https://token.actions.githubusercontent.com"
  subject     = "repo:$GhOrg/${GhRepo}:environment:$GhEnv"
  description = "GitHub Actions OIDC for $GhOrg/$GhRepo ($GhEnv)"
  audiences   = @("api://AzureADTokenExchange")
} | ConvertTo-Json -Depth 3

$tempFic = Join-Path $env:TEMP "fic-$([guid]::NewGuid()).json"
Set-Content -Path $tempFic -Value $ficJson -Encoding utf8

try {
  az ad app federated-credential create --id $ClientId --parameters "@$tempFic" | Out-Null
}
finally {
  Remove-Item $tempFic -ErrorAction SilentlyContinue
}

# 5. Print values for GitHub Actions
Write-Host ""
Write-Host "AZURE_CLIENT_ID=$ClientId"
Write-Host "AZURE_TENANT_ID=$TenantId"
Write-Host "AZURE_SUBSCRIPTION_ID=$SubscriptionId"