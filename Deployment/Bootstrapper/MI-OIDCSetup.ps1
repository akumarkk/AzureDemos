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

    [string]$Location = "eastus2",
    [string]$StateContainer = "tfstate",
    [string]$GhEnv = "dev",
    [string]$IdentityName = "craft-ak-gh-oidc-tf-deploy"
)

$ErrorActionPreference = "Stop"

function Ensure-ResourceGroup {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Name,

        [Parameter(Mandatory = $true)]
        [string]$Region
    )

    $rgExists = az group exists --name $Name
    if ($rgExists -ne "true") {
        Write-Host "Creating resource group '$Name' in '$Region'..."
        az group create --name $Name --location $Region | Out-Null
    }
}

function Ensure-TerraformStateStorage {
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

    Ensure-ResourceGroup -Name $ResourceGroupName -Region $Region

    $storageExists = $true
    try {
        $null = az storage account show --name $StorageAccountName --resource-group $ResourceGroupName 2>$null
        if ($LASTEXITCODE -ne 0) { $storageExists = $false }
    }
    catch {
        $storageExists = $false
    }

    if (-not $storageExists) {
        Write-Host "Creating state storage account '$StorageAccountName' in '$ResourceGroupName'..."
        az storage account create `
            --name $StorageAccountName `
            --resource-group $ResourceGroupName `
            --location $Region `
            --sku Standard_LRS `
            --min-tls-version TLS1_2 `
            --allow-blob-public-access false | Out-Null
    }

    $containerExists = $true
    try {
        $null = az storage container show `
            --name $ContainerName `
            --account-name $StorageAccountName `
            --auth-mode login 2>$null
        if ($LASTEXITCODE -ne 0) { $containerExists = $false }
    }
    catch {
        $containerExists = $false
    }

    if (-not $containerExists) {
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

function Ensure-UserAssignedIdentityWithOidc {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Name,

        [Parameter(Mandatory = $true)]
        [string]$ResourceGroupName,

        [Parameter(Mandatory = $true)]
        [string]$Region,

        [Parameter(Mandatory = $true)]
        [string]$GitHubOrg,

        [Parameter(Mandatory = $true)]
        [string]$GitHubRepo,

        [Parameter(Mandatory = $true)]
        [string]$GitHubEnv
    )

    $identityExists = $true
    try {
        $null = az identity show --name $Name --resource-group $ResourceGroupName 2>$null
        if ($LASTEXITCODE -ne 0) { $identityExists = $false }
    }
    catch {
        $identityExists = $false
    }

    if (-not $identityExists) {
        Write-Host "Creating user-assigned managed identity '$Name'..."
        az identity create `
            --name $Name `
            --resource-group $ResourceGroupName `
            --location $Region | Out-Null
    }

    $clientId = az identity show --name $Name --resource-group $ResourceGroupName --query clientId -o tsv
    $principalId = az identity show --name $Name --resource-group $ResourceGroupName --query principalId -o tsv

    $ficName = "github-$GitHubRepo-env-$GitHubEnv"
    $subject = "repo:$GitHubOrg/${GitHubRepo}:environment:$GitHubEnv"

    $ficExists = $true
    try {
        $null = az identity federated-credential show `
            --name $ficName `
            --identity-name $Name `
            --resource-group $ResourceGroupName 2>$null
        if ($LASTEXITCODE -ne 0) { $ficExists = $false }
    }
    catch {
        $ficExists = $false
    }

    if (-not $ficExists) {
        Write-Host "Creating federated identity credential '$ficName' ($subject)..."
        az identity federated-credential create `
            --name $ficName `
            --identity-name $Name `
            --resource-group $ResourceGroupName `
            --issuer "https://token.actions.githubusercontent.com" `
            --subject $subject `
            --audience "api://AzureADTokenExchange" | Out-Null
    }

    return @{
        ClientId    = $clientId
        PrincipalId = $principalId
    }
}

# 1. Select active subscription and read Tenant ID
az account set --subscription $SubscriptionId
$TenantId = az account show --query tenantId -o tsv

# 2. Ensure target deployment resource group exists
Ensure-ResourceGroup -Name $ResourceGroup -Region $Location

# 3. Ensure User-Assigned Managed Identity + GitHub OIDC Federated Credential exist
$Identity = Ensure-UserAssignedIdentityWithOidc `
    -Name $IdentityName `
    -ResourceGroupName $ResourceGroup `
    -Region $Location `
    -GitHubOrg $GhOrg `
    -GitHubRepo $GhRepo `
    -GitHubEnv $GhEnv

# 4. Ensure Terraform state storage exists
$StateSaId = Ensure-TerraformStateStorage `
    -ResourceGroupName $StateRg `
    -StorageAccountName $StateSa `
    -ContainerName $StateContainer `
    -Region $Location

# 5. Assign Azure RBAC roles to the Managed Identity's Principal ID
az role assignment create `
    --assignee-object-id $Identity.PrincipalId `
    --assignee-principal-type ServicePrincipal `
    --role "Contributor" `
    --scope "/subscriptions/$SubscriptionId/resourceGroups/$ResourceGroup" | Out-Null

az role assignment create `
    --assignee-object-id $Identity.PrincipalId `
    --assignee-principal-type ServicePrincipal `
    --role "Storage Blob Data Contributor" `
    --scope $StateSaId | Out-Null

# 6. Print values for GitHub Actions
Write-Host ""
Write-Host "AZURE_CLIENT_ID=$($Identity.ClientId)"
Write-Host "AZURE_TENANT_ID=$TenantId"
Write-Host "AZURE_SUBSCRIPTION_ID=$SubscriptionId"
Write-Host "MANAGED_IDENTITY_PRINCIPAL_ID=$($Identity.PrincipalId)"