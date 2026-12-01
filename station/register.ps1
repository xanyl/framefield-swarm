# Register on the Windows machine that will process approved episodes.
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$python = Join-Path $root '.venv\Scripts\python.exe'
$entry = Join-Path $PSScriptRoot 'publisher.py'
if (!(Test-Path $python)) { throw "Install the station virtual environment first." }
& $python -c "import boto3, tzdata, PIL"
if ($LASTEXITCODE -ne 0) { throw "Install station/requirements.txt first." }
$action = New-ScheduledTaskAction -Execute $python -Argument ('"{0}" tick' -f $entry) -WorkingDirectory $root
$trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 30)
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 25) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName 'Framefield approved episodes' -Action $action -Trigger $trigger -Settings $settings -Description 'Queue approved Eastern-time episodes and check delivery.' -ErrorAction Stop
