# Windows PowerShell 5.1 or PowerShell 7 on Windows
[CmdletBinding(DefaultParameterSetName='Automatic')]
param(
    [Parameter(ParameterSetName='Window',Mandatory)][ValidateRange(1,3650)][int]$Days,
    [Parameter(ParameterSetName='Range',Mandatory)][datetimeoffset]$Start,
    [Parameter(ParameterSetName='Range')][datetimeoffset]$End = [datetimeoffset]::UtcNow,
    [switch]$ResetToken,
    [string]$Folder = (Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'Weather Exports')
)
$ErrorActionPreference = 'Stop'
$automatic = $PSCmdlet.ParameterSetName -eq 'Automatic'
$null = New-Item -ItemType Directory -Force -Path $Folder
$Folder = (Resolve-Path -LiteralPath $Folder).Path
$cursor = Join-Path $Folder '.ct106-last-export'
$vault = Join-Path $env:LOCALAPPDATA 'WeatherStation'
$null = New-Item -ItemType Directory -Force -Path $vault
$addressFile = Join-Path $vault 'server-ip.txt'
if (Test-Path -LiteralPath $addressFile) {
    $address = (Get-Content -LiteralPath $addressFile -Raw).Trim()
} else {
    $address = (Read-Host 'Trusted InfluxDB LAN IPv4 address').Trim()
}
$ip = [ipaddress]::Parse($address)
if ($ip.AddressFamily -ne 'InterNetwork' -or $address -ne $ip.ToString()) {
    throw 'Enter a valid IPv4 address.'
}
$key = Join-Path $vault "token-$address.xml"
if ($automatic) {
    if (Test-Path -LiteralPath $cursor) {
        $Start = [datetimeoffset]::Parse((Get-Content -LiteralPath $cursor -Raw).Trim())
    } else {
        $Start = [datetimeoffset]'1970-01-01T00:00:00Z'
    }
} elseif ($Days) { $Start = $End.AddDays(-$Days) }
if ($Start -ge $End) { throw 'Start must precede End.' }
$from = $Start.UtcDateTime.ToString('o')
$to = $End.UtcDateTime.ToString('o')
$save = $ResetToken -or !(Test-Path -LiteralPath $key)
if ($save) {
    $secret = Read-Host 'InfluxDB token for Nodal/weather (hidden)' -AsSecureString
    if (!$secret.Length) { throw 'Empty token.' }
} else { $secret = Import-Clixml -LiteralPath $key }
$query = @"
from(bucket: "weather")
  |> range(start: $from, stop: $to)
  |> filter(fn: (r) => r._measurement == "weather" and r.device == "esp32-garage")
  |> filter(fn: (r) => contains(value: r._field, set: ["temperature_f","pressure_hpa","humidity","rssi","battery_voltage","battery_percent"]))
  |> pivot(rowKey: ["_time"], columnKey: ["_field"], valueColumn: "_value")
  |> group(columns: [])
  |> sort(columns: ["_time"])
"@
$body = @{query=$query;type='flux';dialect=@{annotations=@();header=$true}} | ConvertTo-Json -Depth 5
$headers = @{Accept='application/csv';Authorization='Token ' + ([pscredential]::new('station',$secret)).GetNetworkCredential().Password}
$endpoint = "http://${address}:8086/api/v2/query?org=Nodal"
try {
    $response = Invoke-WebRequest -UseBasicParsing -Uri $endpoint -Method Post -Headers $headers -Body $body -ContentType 'application/json' -MaximumRedirection 0 -TimeoutSec 300
} finally { $headers.Clear() }
if ($response.StatusCode -ne 200) { throw 'Query failed. Check token access.' }
$csv = $response.Content
if ($csv -is [byte[]]) { $csv = [Text.Encoding]::UTF8.GetString($csv) }
if ($csv -match '(?m)^,?error,reference') { throw 'InfluxDB reported a query error. Export position unchanged.' }
$fields = @('_time','battery_percent','battery_voltage','humidity','pressure_hpa','rssi','temperature_f')
if ([string]::IsNullOrWhiteSpace($csv)) { Write-Host 'No new readings. Export position unchanged.'; return }
$csv = $csv.TrimStart([char]0xFEFF) -replace '^,result,table,','unused,result,table,'
$rows = @($csv | ConvertFrom-Csv)
if (!$rows.Count) { Write-Host 'No new readings. Export position unchanged.'; return }
foreach ($field in $fields) {
    if ($field -notin $rows[0].PSObject.Properties.Name) { throw "Missing field $field. No export saved." }
}
$file = Join-Path $Folder ('weather-' + $End.UtcDateTime.ToString('yyyyMMdd-HHmmss') + 'Z-' + [guid]::NewGuid().ToString('N').Substring(0,6) + '.csv')
$tmp = "$file.partial"
try {
    $rows | ForEach-Object {
        if ($_._time -notmatch '^\d{4}-\d\d-\d\dT' ) { throw 'Invalid timestamp in response.' }
        $_
    } | Select-Object -Property $fields | Export-Csv -LiteralPath $tmp -NoTypeInformation -Encoding UTF8
    Move-Item -LiteralPath $tmp -Destination $file
} finally { if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp } }
Set-Content -LiteralPath $addressFile -Value $address -Encoding ascii
if ($save) { $secret | Export-Clixml -LiteralPath $key }
if ($automatic) { Set-Content -LiteralPath $cursor -Value $to -Encoding ascii }
Write-Host "Saved $($rows.Count) readings to $file"
Write-Host "UTC range $from to $to (end excluded)"
