param(
    [Parameter(Mandatory = $true)] [string]$SubscriptionId,   # name or GUID
    [Parameter(Mandatory = $true)] [string]$ResourceGroup,
    [Parameter(Mandatory = $true)] [string]$StateRg,
    [Parameter(Mandatory = $true)] [string]$StateSa,
    [Parameter(Mandatory = $true)] [string]$GhOrg,
    [Parameter(Mandatory = $true)] [string]$GhRepo,

    [string]$Location = "eastus2",
    [string]$StateContainer = "tfstate",
    [string]$GhEnv = "dev",
    [string]$IdentityName = "craft-ak-gh-oidc-tf-deploy"
)

$ErrorActionPreference = "Stop"

# Windows PowerShell does not stop on a failed native command, so check az's exit code explicitly.
function Assert-AzSuccess {
    param([Parameter(Mandatory = $true)][string]$Step)
    if ($LASTEXITCODE -ne 0) { throw "az CLI failed: $Step (exit code $LASTEXITCODE)" }
}

# Runs an az command without stopping the script when az writes to stderr.
# Returns @{ Ok = <bool>; Out = <stdout text>; Err = <stderr text> }.
function Invoke-AzSafe {
    param([Parameter(Mandatory = $true)][string[]]$Arguments)
    $ErrorActionPreference = "Continue"      # local to this function
    $out = & az @Arguments 2>&1
    $ok  = ($LASTEXITCODE -eq 0)
    $text = ($out | Where-Object { $_ -isnot [System.Management.Automation.ErrorRecord] } | Out-String).Trim()
    $err  = ($out | Where-Object { $_ -is    [System.Management.Automation.ErrorRecord] } | ForEach-Object { $_.ToString() }) -join ' '
    return @{ Ok = $ok; Out = $text; Err = $err }
}

function Ensure-ResourceProvider {
    param([Parameter(Mandatory = $true)][string]$Namespace)

    $state = az provider show --namespace $Namespace --query registrationState -o tsv
    Assert-AzSuccess "read provider $Namespace"
    if ($state -ne "Registered") {
        Write-Host "Registering resource provider '$Namespace' (can take a few minutes)..."
        az provider register --namespace $Namespace --wait | Out-Null
        Assert-AzSuccess "register provider $Namespace"
    }
}

function Ensure-ResourceGroup {
    param(
        [Parameter(Mandatory = $true)][string]$Name,
        [Parameter(Mandatory = $true)][string]$Region
    )

    if ((az group exists --name $Name) -ne "true") {
        Write-Host "Creating resource group '$Name' in '$Region'..."
        az group create --name $Name --location $Region | Out-Null
        Assert-AzSuccess "create resource group $Name"
    }
}

function Ensure-UserAssignedIdentityWithOidc {
    param(
        [Parameter(Mandatory = $true)][string]$Name,
        [Parameter(Mandatory = $true)][string]$ResourceGroupName,
        [Parameter(Mandatory = $true)][string]$Region,
        [Parameter(Mandatory = $true)][string]$GitHubOrg,
        [Parameter(Mandatory = $true)][string]$GitHubRepo,
        [Parameter(Mandatory = $true)][string]$GitHubEnv
    )

    $identity = az identity list --resource-group $ResourceGroupName `
        --query "[?name=='$Name'] | [0].{clientId:clientId, principalId:principalId}" -o json | ConvertFrom-Json
    Assert-AzSuccess "look up identity $Name"

    if (-not $identity) {
        Write-Host "Creating user-assigned managed identity '$Name'..."
        $identity = az identity create --name $Name --resource-group $ResourceGroupName --location $Region `
            --query "{clientId:clientId, principalId:principalId}" -o json | ConvertFrom-Json
        Assert-AzSuccess "create identity $Name"
    }

    $ficName = "github-$GitHubRepo-env-$GitHubEnv"
    $subject = "repo:$GitHubOrg/${GitHubRepo}:environment:$GitHubEnv"
    $issuer  = "https://token.actions.githubusercontent.com"

    $fic = az identity federated-credential list --identity-name $Name --resource-group $ResourceGroupName `
        --query "[?name=='$ficName'] | [0].{subject:subject, issuer:issuer}" -o json | ConvertFrom-Json
    Assert-AzSuccess "look up federated credential $ficName"

    if (-not $fic) {
        Write-Host "Creating federated identity credential '$ficName' ($subject)..."
        az identity federated-credential create --name $ficName --identity-name $Name `
            --resource-group $ResourceGroupName --issuer $issuer --subject $subject `
            --audiences "api://AzureADTokenExchange" | Out-Null
        Assert-AzSuccess "create federated credential $ficName"
    }
    elseif ($fic.subject -ne $subject -or $fic.issuer -ne $issuer) {
        Write-Host "Updating federated identity credential '$ficName' to subject '$subject'..."
        az identity federated-credential update --name $ficName --identity-name $Name `
            --resource-group $ResourceGroupName --issuer $issuer --subject $subject `
            --audiences "api://AzureADTokenExchange" | Out-Null
        Assert-AzSuccess "update federated credential $ficName"
    }

    return $identity
}

function Ensure-TerraformStateStorage {
    param(
        [Parameter(Mandatory = $true)][string]$ResourceGroupName,
        [Parameter(Mandatory = $true)][string]$StorageAccountName,
        [Parameter(Mandatory = $true)][string]$ContainerName,
        [Parameter(Mandatory = $true)][string]$Region
    )

    Ensure-ResourceGroup -Name $ResourceGroupName -Region $Region

    # Storage account names are globally unique: search every subscription you can access,
    # starting with the current one, so a re-run finds an account wherever it was created.
    $current = az account show --query id -o tsv
    $subs = @($current) + @(az account list --query "[?state=='Enabled'].id" -o tsv | Where-Object { $_ -ne $current })
    $sa = $null
    foreach ($sub in $subs) {
        $r = Invoke-AzSafe @("storage", "account", "list", "--subscription", $sub,
            "--query", "[?name=='$StorageAccountName'] | [0].{id:id, rg:resourceGroup, sub:'$sub'}", "-o", "json")
        if (-not $r.Ok) {
            Write-Warning "Skipping subscription $sub (cannot list storage accounts): $($r.Err)"
            continue
        }
        if ($r.Out -and $r.Out -ne "null") {
            $sa = $r.Out | ConvertFrom-Json
            break
        }
    }

    if ($sa) {
        Write-Host "Storage account '$StorageAccountName' already exists (subscription $($sa.sub), RG '$($sa.rg)'). Using it."
    }
    else {
        $check = az storage account check-name --name $StorageAccountName -o json | ConvertFrom-Json
        Assert-AzSuccess "check storage account name $StorageAccountName"
        if (-not $check.nameAvailable) {
            Write-Warning "Storage account name '$StorageAccountName' is taken, but not in any subscription you can access. Skipping state storage setup; pass a different -StateSa to create one."
            return $null
        }

        Write-Host "Creating state storage account '$StorageAccountName' in '$ResourceGroupName'..."
        $sa = az storage account create --name $StorageAccountName --resource-group $ResourceGroupName `
            --location $Region --sku Standard_LRS --min-tls-version TLS1_2 --allow-blob-public-access false `
            --query "{id:id, rg:resourceGroup, sub:'$current'}" -o json | ConvertFrom-Json
        Assert-AzSuccess "create storage account $StorageAccountName"
    }

    # Management-plane container commands: need Azure RBAC on the account, not a blob data role.
    $exists = az storage container-rm exists --subscription $sa.sub --storage-account $StorageAccountName `
        --resource-group $sa.rg --name $ContainerName --query exists -o tsv
    Assert-AzSuccess "check blob container $ContainerName"

    if ($exists -ne "true") {
        Write-Host "Creating blob container '$ContainerName' in '$StorageAccountName'..."
        az storage container-rm create --subscription $sa.sub --storage-account $StorageAccountName `
            --resource-group $sa.rg --name $ContainerName | Out-Null
        Assert-AzSuccess "create blob container $ContainerName"
    }

    return $sa.id
}

function Ensure-RoleAssignmentSafe {
    param(
        [Parameter(Mandatory = $true)] [string]$PrincipalId,
        [Parameter(Mandatory = $true)] [string]$RoleName,
        [Parameter(Mandatory = $true)] [string]$Scope
    )

    $ErrorActionPreference = "Continue"   # local: az stderr warnings must not count as failures

    $existing = $null
    $listOk = $false

    try {
        $out = & az role assignment list `
            --assignee $PrincipalId `
            --role $RoleName `
            --scope $Scope `
            --query "[].id" -o tsv 2>&1

        if ($LASTEXITCODE -eq 0) {
            $listOk = $true
            $existing = ($out | Out-String).Trim()
        }
        else {
            Write-Warning "Could not list '$RoleName' assignments on '$Scope' (exit code $LASTEXITCODE): $($out -join ' ')"
        }
    }
    catch {
        Write-Warning "Could not list '$RoleName' assignments on '$Scope': $($_.Exception.Message)"
    }

    if ($listOk -and -not [string]::IsNullOrWhiteSpace($existing)) {
        Write-Host "Role '$RoleName' already assigned on '$Scope'."
        return
    }

    try {
        $createOut = & az role assignment create `
            --assignee-object-id $PrincipalId `
            --assignee-principal-type ServicePrincipal `
            --role $RoleName `
            --scope $Scope 2>&1

        if ($LASTEXITCODE -ne 0) {
            Write-Warning "Could not assign '$RoleName' on '$Scope' (exit code $LASTEXITCODE): $($createOut -join ' '). Have an Owner/User Access Administrator run this with PrincipalId '$PrincipalId'."
        }
        else {
            Write-Host "Assigned '$RoleName' on '$Scope'."
        }
    }
    catch {
        Write-Warning "Could not assign '$RoleName' on '$Scope': $($_.Exception.Message). Have an Owner/User Access Administrator run this with PrincipalId '$PrincipalId'."
    }
}

# 1. Select subscription; resolve a name (e.g. 'ITSDev') to its GUID for ARM scopes
az account set --subscription $SubscriptionId
Assert-AzSuccess "set subscription $SubscriptionId"
$SubscriptionGuid = (az account show --query id -o tsv).Trim()
if ([string]::IsNullOrWhiteSpace($SubscriptionGuid)) {
    throw "SubscriptionGuid is empty. Run 'az account set --subscription <GUID>' first."
}
$TenantId = (az account show --query tenantId -o tsv).Trim()
$RgScope  = "/subscriptions/$SubscriptionGuid/resourceGroups/$ResourceGroup"

# 2. Resource providers used below
foreach ($ns in "Microsoft.ManagedIdentity", "Microsoft.Storage") {
    Ensure-ResourceProvider -Namespace $ns
}

# 3. Deployment resource group
Ensure-ResourceGroup -Name $ResourceGroup -Region $Location

# 4. Managed identity + GitHub OIDC federated credential
$Identity = Ensure-UserAssignedIdentityWithOidc -Name $IdentityName -ResourceGroupName $ResourceGroup `
    -Region $Location -GitHubOrg $GhOrg -GitHubRepo $GhRepo -GitHubEnv $GhEnv

# 5. Terraform state storage
$StateSaId = Ensure-TerraformStateStorage -ResourceGroupName $StateRg -StorageAccountName $StateSa `
    -ContainerName $StateContainer -Region $Location

# 6. RBAC for the identity
Ensure-RoleAssignmentSafe -PrincipalId $Identity.principalId -RoleName "Contributor" -Scope $RgScope
if ($StateSaId) {
    Ensure-RoleAssignmentSafe -PrincipalId $Identity.principalId -RoleName "Storage Blob Data Contributor" -Scope $StateSaId
}

# 7. Values for GitHub Actions
Write-Host ""
Write-Host "AZURE_CLIENT_ID=$($Identity.clientId)"
Write-Host "AZURE_TENANT_ID=$TenantId"
Write-Host "AZURE_SUBSCRIPTION_ID=$SubscriptionGuid"
Write-Host "MANAGED_IDENTITY_PRINCIPAL_ID=$($Identity.principalId)"
