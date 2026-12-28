# Applies "PLAN - Penumbra folders.csv" to Penumbra's sort data (Windows PowerShell 5.1).
# Only touches Penumbra's config dir (mod_data.db Folder field + mod_filesystem\organization.json).
# Never touches the mod files. Refuses to run while the game is open unless -DbPath points at a copy.
param(
  [string]$ConfigDir = "$env:APPDATA\XIVLauncher\pluginConfigs\Penumbra",
  [string]$DbPath = "",
  [string]$Plan = "E:\custom14mods\PLAN - Penumbra folders.csv",
  [string]$BackupRoot = "E:\custom14mods\_backups"
)
$ErrorActionPreference = 'Stop'
$live = ($DbPath -eq "")
if ($live) {
  if (Get-Process ffxiv_dx11 -ErrorAction SilentlyContinue) { throw "FFXIV is running; close it first." }
  $DbPath = Join-Path $ConfigDir 'mod_data.db'
  $stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
  $bk = Join-Path $BackupRoot "penumbra-config-$stamp"
  New-Item -ItemType Directory -Force $bk | Out-Null
  Copy-Item -LiteralPath $DbPath -Destination $bk
  Copy-Item -LiteralPath (Join-Path $ConfigDir 'mod_filesystem') -Destination $bk -Recurse
  "Backup: $bk"
}
# LiteDB lookups must use .NET's ICU string ordering (as in-game), so the edit runs under .NET 9,
# not Windows PowerShell's .NET Framework (whose collation broke _id lookups for 6 mods).
$rows = Import-Csv -LiteralPath $Plan -Encoding UTF8
$tool = "E:\custom14mods\_tools\penumbra_folders"
$tsv = Join-Path $tool 'plan.tsv'
[IO.File]::WriteAllText($tsv, (($rows | % { "$($_.mod_folder)`t$($_.proposed_folder)" }) -join "`n") + "`n", (New-Object Text.UTF8Encoding($false)))
& dotnet (Join-Path $tool 'SetFolders.exe') $DbPath $tsv
if ($LASTEXITCODE -ne 0) { throw "SetFolders failed ($LASTEXITCODE); organization.json left unchanged." }

# Folder list: every folder of the plan plus its parents (old empty folders dropped).
$folders = New-Object System.Collections.Generic.SortedSet[string]
foreach ($r in $rows) {
  $parts = $r.proposed_folder -split '/'
  for ($i = 1; $i -le $parts.Count; $i++) { [void]$folders.Add(($parts[0..($i-1)] -join '/')) }
}
$orgPath = if ($live) { Join-Path $ConfigDir 'mod_filesystem\organization.json' } else { Join-Path (Split-Path $DbPath) 'organization.json' }
$sb = New-Object System.Text.StringBuilder
[void]$sb.Append("{`n`t`"Version`": 1,`n`t`"Folders`": {`n")
$list = @($folders)
for ($i = 0; $i -lt $list.Count; $i++) {
  $name = $list[$i].Replace('\','\\').Replace('"','\"')
  $sep = if ($i -lt $list.Count - 1) { ',' } else { '' }
  [void]$sb.Append("`t`t`"$name`": {}$sep`n")
}
[void]$sb.Append("`t},`n`t`"Separators`": {}`n}")
[IO.File]::WriteAllText($orgPath, $sb.ToString(), (New-Object Text.UTF8Encoding($false)))
"Wrote $($list.Count) folders to $orgPath"
