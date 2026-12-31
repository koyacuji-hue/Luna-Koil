param([switch]$Test,[switch]$Browser)
$ErrorActionPreference='Stop'
$base="$HOME\.lmstudio\extensions\backends"
$env:Path="$base\vendor\win-llama-cuda12-vendor-v2;$env:Path"
$server="$base\llama.cpp-win-x86_64-nvidia-cuda12-avx2-2.87.0\llama-server.exe"
$model="$HOME\.lmstudio\models\mradermacher\Huihui-Qwen3.5-9B-abliterated-GGUF\Huihui-Qwen3.5-9B-abliterated.Q4_K_S.gguf"
if(!(Test-Path $model) -or !(Test-Path $server)){throw 'Local model or CUDA runtime missing.'}
if([Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners().Port | Where-Object {$_ -in 18181,18182}){throw 'Luna port already in use.'}
$env:LUNA_SESSION=[guid]::NewGuid().ToString()
Write-Host 'Loading Luna on the GPU...'
$p=Start-Process -FilePath $server -WindowStyle Hidden -PassThru -ArgumentList "--offline -m `"$model`" --host 127.0.0.1 --port 18181 -c 4096 -np 1 -ngl 99 -t 6 --reasoning-budget 0 --alias luna --api-key $env:LUNA_SESSION"
try {
  $ready=$false
  for($i=0;$i -lt 120;$i++){
    if($p.HasExited){throw 'Model server exited during startup.'}
    try {
      $r=Invoke-RestMethod 'http://127.0.0.1:18181/health' -TimeoutSec 2
      if($r.status -eq 'ok'){$ready=$true;break}
    } catch {}
    Start-Sleep -Milliseconds 500
  }
  if(!$ready -or $p.HasExited){throw 'Model did not become ready.'}
  if($Test -and $Browser){node "$PSScriptRoot\chat.mjs" --test --browser}
  elseif($Test){node "$PSScriptRoot\chat.mjs" --test}
  else{node "$PSScriptRoot\chat.mjs"}
  if($LASTEXITCODE){throw 'Luna exited with an error.'}
} finally {
  if(!$p.HasExited){$p.Kill();$p.WaitForExit()}
}
