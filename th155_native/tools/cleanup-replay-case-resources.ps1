param([switch]$Delete)
$ErrorActionPreference = 'Stop'
function Get-Sha256([string]$Path) {
    $stream = [IO.File]::OpenRead($Path)
    $algorithm = [Security.Cryptography.SHA256]::Create()
    try { return ([BitConverter]::ToString($algorithm.ComputeHash($stream))).Replace('-', '').ToLowerInvariant() }
    finally { $algorithm.Dispose(); $stream.Dispose() }
}
$project = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$artifacts = [IO.Path]::GetFullPath((Join-Path $project 'artifacts'))
$prefix = $artifacts.TrimEnd('\') + '\'
$cases = @('first-difference-01','first-difference-01-terminal','first-difference-01-fixed','first-difference-01-equal-regression','second-difference-native-new','second-difference-tenshi-native')
$targets = @()
foreach ($case in $cases) {
    $casePath = Join-Path $artifacts $case
    $bank = [IO.Path]::GetFullPath((Join-Path $casePath 'assets'))
    if (-not (Test-Path -LiteralPath $bank)) { continue }
    if (-not $bank.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase)) { throw 'Target outside artifacts' }
    if ((Get-Item -LiteralPath $bank).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Refusing reparse point' }
    $proof = Get-Content -LiteralPath (Join-Path $casePath 'resource-compaction.json') -Raw | ConvertFrom-Json
    if (-not $proof.ready_for_resource_tree_removal -or $proof.redundant_tree -ne $bank) { throw 'Compaction proof mismatch' }
    $manifest = Join-Path $proof.shared_source 'manifest.json'
    if ((Get-Sha256 $manifest) -ne $proof.source_manifest_sha256) { throw 'Shared source changed' }
    foreach ($entry in $proof.saved_private_files.PSObject.Properties) {
        $snapshot = Join-Path (Join-Path $casePath 'minimal-assets') $entry.Name
        $original = Join-Path $bank $entry.Name
        foreach ($path in @($snapshot,$original)) {
            if ((Get-Sha256 $path) -ne $entry.Value) { throw "Private evidence changed: $path" }
        }
    }
    $targets += $bank
}
$targets | ForEach-Object { Write-Output $_ }
if (-not $Delete) { Write-Output 'Preview only. Add -Delete to remove only these verified redundant resource trees.'; exit 0 }
foreach ($bank in $targets) { Remove-Item -LiteralPath $bank -Recurse -Force }
Write-Output "Removed $($targets.Count) redundant trees. Minimal inputs, logs, reports, shared resources, saves and replay corpus retained."
