# Generates a Vindex remote access token and stores it locally (not in repo).
# Usage: powershell -ExecutionPolicy Bypass -File scripts\generate_remote_token.ps1
$ErrorActionPreference = 'Stop'
$dir = Join-Path $env:LOCALAPPDATA 'VindexTrader\secrets'
New-Item -ItemType Directory -Force -Path $dir | Out-Null
$tokenPath = Join-Path $dir 'remote_access_token.txt'
$bytes = New-Object byte[] 48
[System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
$token = [Convert]::ToBase64String($bytes).TrimEnd('=').Replace('+','-').Replace('/','_')
Set-Content -Path $tokenPath -Value $token -NoNewline -Encoding ASCII
# Restrict ACL to current user
$acl = Get-Acl $tokenPath
$acl.SetAccessRuleProtection($true, $false)
$rule = New-Object System.Security.AccessControl.FileSystemAccessRule($env:USERNAME,'FullControl','Allow')
$acl.SetAccessRule($rule)
Set-Acl -Path $tokenPath -AclObject $acl
Write-Output "Remote access token generated and stored locally."
Write-Output "Token file: $tokenPath"
Write-Output "Do NOT commit this file. Do NOT paste the token into chat."
Write-Output "To use in browser console (local session only): sessionStorage.setItem('vindex_remote_token','<token-from-file>')"
