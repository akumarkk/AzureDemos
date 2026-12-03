
[CmdletBinding()]
param (
    [Parameter(Mandatory = $true, HelpMessage = "Target Azure Subscription ID")]
    [string]$SubscriptionId,

    [Parameter(Mandatory = $false, HelpMessage = "Entra ID Object ID to audit (defaults to current signed-in user)")]
    [string]$ObjectId,

    [Parameter(Mandatory = $false, HelpMessage = "Optional folder path to export results as CSV files")]
    [string]$ExportCsvPath
)

$ErrorActionPreference = "Stop"
$SubId = $SubscriptionId
$MyOid = if ($ObjectId) { $ObjectId } else { (Get-AzContext).Account.Id }

Set-AzContext -SubscriptionId $SubId | Out-Null

Write-Host "`n--- 1. YOUR RBAC ROLE RESTRICTIONS ---" -ForegroundColor Yellow
Get-AzRoleAssignment -ObjectId $MyOid -ExpandPrincipalGroups | ForEach-Object {
    $RoleDef = Get-AzRoleDefinition -Name $_.RoleDefinitionName
    [PSCustomObject]@{
        Role           = $_.RoleDefinitionName
        Scope          = $_.Scope
        AllowedActions = ($RoleDef.Actions -join "; ")
        BlockedActions = if ($RoleDef.NotActions) { ($RoleDef.NotActions -join "; ") } else { "None" }
        DataActions    = if ($RoleDef.DataActions) { ($RoleDef.DataActions -join "; ") } else { "NONE (All data-plane reads/writes blocked)" }
    }
} | Format-List

Write-Host "--- 2. DENY ASSIGNMENTS ---" -ForegroundColor Yellow
$DenyAssignments = Get-AzDenyAssignment -Scope "/subscriptions/$SubId"
if ($DenyAssignments) {
    $DenyAssignments | Select-Object DenyAssignmentName, Scope, Description | Format-Table -AutoSize
} else {
    Write-Host "No Deny Assignments found."
}

Write-Host "`n--- 3. ASSIGNED AZURE POLICIES ---" -ForegroundColor Yellow
$Policies = Get-AzPolicyAssignment -Scope "/subscriptions/$SubId"
if ($Policies) {
    $Policies | Select-Object Name, DisplayName, EnforcementMode, Scope | Format-Table -AutoSize
} else {
    Write-Host "No Policy Assignments found."
}

Write-Host "`n--- 4. RESOURCE LOCKS ---" -ForegroundColor Yellow
$Locks = Get-AzResourceLock
if ($Locks) {
    $Locks | Select-Object Name, LockLevel, ResourceName, ResourceType, ResourceGroupName | Format-Table -AutoSize
} else {
    Write-Host "No Resource Locks found."
}