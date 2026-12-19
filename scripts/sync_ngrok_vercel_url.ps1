# Syncs current ngrok public URL to Vercel env vars and redeploys frontend.
# Requires: ngrok running locally (4040 API), vercel CLI authenticated locally.
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$project = 'vindex-trader'

# Discover tunnel
$tunnels = Invoke-RestMethod -Uri 'http://127.0.0.1:4040/api/tunnels' -TimeoutSec 5
$pub = ($tunnels.tunnels | Where-Object { $_.public_url -like 'https*' } | Select-Object -First 1).public_url
if (-not $pub) { throw 'No ngrok HTTPS tunnel found. Start ngrok first.' }
$api = $pub.TrimEnd('/')
$ws = ($api -replace '^https:', 'wss:') + '/ws?ngrok-skip-browser-warning=1'
Write-Output "Discovered tunnel: $api"

# Verify API through tunnel (expects 401/200 depending on auth; just check reachable)
try {
  $code = (Invoke-WebRequest -Uri "$api/api/health" -UseBasicParsing -TimeoutSec 10 -SkipHttpErrorCheck).StatusCode
} catch {
  $code = 'ERR'
}
Write-Output "Tunnel health check status (401 means proxy up/auth enforced): $code"
if ($code -eq 'ERR' -or $code -ge 500) { throw "Tunnel not healthy: $code" }

# Update Vercel env vars using local CLI auth (no token printed)
$node = "node"
$script = @"
const fs=require('fs');
const auth=JSON.parse(fs.readFileSync(process.env.APPDATA+'\\\\com.vercel.cli\\\\Data\\\\auth.json','utf8'));
const token=auth.token;
(async()=>{
 const envs=[
  {key:'VINDEX_API_BASE_URL',value:process.argv[1],type:'plain',target:['production','preview']},
  {key:'VINDEX_WS_URL',value:process.argv[2],type:'plain',target:['production','preview']},
  {key:'VINDEX_ENVIRONMENT',value:'production',type:'plain',target:['production','preview']},
  {key:'VINDEX_READ_ONLY_REMOTE',value:'true',type:'plain',target:['production','preview']}
 ];
 for(const e of envs){
  const res=await fetch('https://api.vercel.com/v10/projects/prj_D1ILCIUjfnPRLEhza9pYe51uK1ow/env?teamId=team_RqPbwcBvAEMlZkroAlR0FoKb&upsert=true',{method:'POST',headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},body:JSON.stringify(e)});
  console.log(e.key+':'+res.status);
 }
})().catch(e=>{ console.error('env update failed'); process.exit(1); });
"@
$tmpJs = Join-Path $env:TEMP 'vindex_sync_env.js'
Set-Content -Path $tmpJs -Value $script -Encoding UTF8
& $node $tmpJs $api $ws
if ($LASTEXITCODE -ne 0) { throw 'Failed to update Vercel env vars' }

# Redeploy (temp copy, rootDirectory toggle)
Write-Output "Redeploying Vercel production frontend..."
$tmp = Join-Path $env:TEMP 'vindex-web-deploy-sync'
if (Test-Path $tmp) { Remove-Item -Recurse -Force $tmp }
New-Item -ItemType Directory -Force -Path $tmp | Out-Null
Copy-Item -Recurse -Force (Join-Path $repo 'web\*') $tmp
Remove-Item -Recurse -Force (Join-Path $tmp '.vercel') -ErrorAction SilentlyContinue
$toggle = @"
const fs=require('fs'); const auth=JSON.parse(fs.readFileSync(process.env.APPDATA+'\\\\com.vercel.cli\\\\Data\\\\auth.json','utf8')); const token=auth.token;
(async()=>{ const v=process.argv[1]==='null'?null:'web'; const res=await fetch('https://api.vercel.com/v9/projects/prj_D1ILCIUjfnPRLEhza9pYe51uK1ow?teamId=team_RqPbwcBvAEMlZkroAlR0FoKb',{method:'PATCH',headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},body:JSON.stringify({rootDirectory:v})}); console.log(res.status); })();
"@
$tmpToggle = Join-Path $env:TEMP 'vindex_toggle_root.js'
Set-Content -Path $tmpToggle -Value $toggle -Encoding UTF8
& $node $tmpToggle null | Out-Null
Push-Location $tmp
try {
  vercel deploy --prod --yes --project vindex-trader
} finally {
  Pop-Location
  & $node $tmpToggle web | Out-Null
}
Write-Output "Sync complete. Production should use: $api"
