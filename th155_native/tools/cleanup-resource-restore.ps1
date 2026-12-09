param([switch]$Delete)
$ErrorActionPreference = 'Stop'
$project = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$scratch = [IO.Path]::GetFullPath((Join-Path $project 'build\resource-restore'))
if (-not (Test-Path -LiteralPath $scratch -PathType Container)) { Write-Output 'No restore scratch directory.'; exit 0 }
$prefix = $scratch.TrimEnd('\') + '\'
$names = @('base','visual-base','visual-pinned','actor','stages','layouts','bank','binding-seed','music-audit-seed','music-audit')
$targets = @(Get-ChildItem -LiteralPath $scratch -Directory | Where-Object { $_.Name -in $names -or $_.Name -like 'recipe-*' })
foreach ($target in $targets) {
    $absolute = [IO.Path]::GetFullPath($target.FullName)
    if (-not $absolute.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase)) { throw "Target leaves restore scratch directory: $absolute" }
    if ($target.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Refusing reparse point: $absolute" }
}
$targets | ForEach-Object { Write-Output $_.FullName }
if (-not $Delete) { Write-Output 'Preview only. Add -Delete to remove only the listed generated scratch directories.'; exit 0 }
$prepared = Join-Path $project 'build\prepared-resources'
$report = Join-Path $prepared 'preparation-report.json'
if (-not (Test-Path -LiteralPath $report -PathType Leaf)) { throw 'Missing completed prepared-resource report.' }
$state = Get-Content -LiteralPath $report -Raw | ConvertFrom-Json
if (-not $state.passed -or $state.verified -ne 13456) { throw 'Prepared resources are not complete; scratch retained.' }
$source = Join-Path $project 'runtime\resource-source.json'
if (-not (Test-Path -LiteralPath $source -PathType Leaf)) { throw 'Runtime source record missing; scratch retained.' }
$runtime = Get-Content -LiteralPath $source -Raw | ConvertFrom-Json
if ([IO.Path]::GetFullPath($runtime.source) -ne [IO.Path]::GetFullPath($prepared)) { throw 'Runtime still references another bank; scratch retained.' }
foreach ($target in $targets) { Remove-Item -LiteralPath $target.FullName -Recurse -Force }
Write-Output "Removed $($targets.Count) generated scratch directories. Prepared resources, runtime, logs and imported evidence retained."
