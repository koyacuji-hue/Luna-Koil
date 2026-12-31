param([switch]$Hold5,[switch]$Fresh5,[switch]$Pairs5,[switch]$Sprint5Test,[switch]$WorkshopTest,[switch]$Sprint4Test,[switch]$Sprint3Test,[switch]$Test,[switch]$Browser,[switch]$DesktopTest,[switch]$VisionTest,[switch]$Vision,[switch]$Sprint2Test,[switch]$PlannerProbe)
$ErrorActionPreference='Stop'
$base="$HOME\.lmstudio\extensions\backends"
$env:Path="$base\vendor\win-llama-cuda12-vendor-v2;$env:Path"
$server="$base\llama.cpp-win-x86_64-nvidia-cuda12-avx2-2.87.0\llama-server.exe"
$model="$HOME\.lmstudio\models\mradermacher\Huihui-Qwen3.5-9B-abliterated-GGUF\Huihui-Qwen3.5-9B-abliterated.Q4_K_S.gguf"
if(!(Test-Path $model) -or !(Test-Path $server)){throw 'Local model or CUDA runtime missing.'}
if([Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners().Port | Where-Object {$_ -in 18181,18182}){throw 'Luna port already in use.'}
$env:LUNA_SESSION=[guid]::NewGuid().ToString()
$visionArgs=''
$ctx=4096
$env:LUNA_VISION='0'
if($VisionTest -or $Vision){
  $env:LUNA_VISION='1'
  $proj=$model.Replace('.Q4_K_S.gguf','.mmproj-f16.gguf')
  if(!(Test-Path -LiteralPath $proj)){throw 'Existing vision projector not found; no download.'}
  $os=Get-CimInstance Win32_OperatingSystem
  $free=[int]((& nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits).Trim())
  if($os.FreePhysicalMemory -lt (4GB/1KB) -or $free -lt 6500){throw 'Insufficient free memory for the conservative synthetic vision probe. Close other workloads first.'}
  Write-Host "Vision preflight: $free MiB GPU free; $([Math]::Round($os.FreePhysicalMemory/1MB,2)) GiB RAM free."
  $ctx=2048
  $visionArgs=" --mmproj `"$proj`" --image-max-tokens 256"
}
Write-Host 'Loading Luna on the GPU...'
$p=Start-Process -FilePath $server -WindowStyle Hidden -PassThru -ArgumentList "--offline -m `"$model`" --host 127.0.0.1 --port 18181 -c $ctx -np 1 -ngl 99 -t 6 --reasoning-budget 0 --alias luna --api-key $env:LUNA_SESSION$visionArgs"
try {
  $ready=$false
  for($i=0;$i -lt 480;$i++){
    if($p.HasExited){throw 'Model server exited during startup.'}
    try {
      $r=Invoke-RestMethod 'http://127.0.0.1:18181/health' -TimeoutSec 2
      if($r.status -eq 'ok'){$ready=$true;break}
    } catch {}
    Start-Sleep -Milliseconds 500
  }
  if(!$ready -or $p.HasExited){throw 'Model did not become ready.'}
  $py="$env:APPDATA\uv\python\cpython-3.12.13-windows-x86_64-none\python.exe"
  if($Hold5){& $py -B -E -s "$PSScriptRoot\hold5.py"} elseif($Fresh5){& $py -B -E -s "$PSScriptRoot\fresh5.py"} elseif($Pairs5){& $py -B -E -s "$PSScriptRoot\pairs5.py"} elseif($Sprint5Test){& $py -B -E -s "$PSScriptRoot\verify_s05.py"} elseif($WorkshopTest){& $py -B -E -s "$PSScriptRoot\probe_s04.py"} elseif($Sprint4Test){& $py -B -E -s "$PSScriptRoot\verify_sprint4.py"} elseif($Sprint3Test){& $py -B -E -s "$PSScriptRoot\verify_sprint3.py"} elseif($VisionTest){& $py -B -E -s "$PSScriptRoot\verify_vision.py"} elseif($PlannerProbe){& $py -B -E -s "$PSScriptRoot\verify_plan_probe.py"} elseif($Sprint2Test){& $py -B -E -s "$PSScriptRoot\verify_sprint2.py"} elseif($DesktopTest){& $py -B -E -s "$PSScriptRoot\verify_desktop.py"} elseif($Test -and $Browser){& $py -B -E -s "$PSScriptRoot\verify.py" --browser} elseif($Test){& $py -B -E -s "$PSScriptRoot\verify.py"}
  else{& $py -B -E -s "$PSScriptRoot\service.py"}
  if($LASTEXITCODE){throw 'Developer service stopped with errors.'}
} finally {
  if(!$p.HasExited){$p.Kill();$p.WaitForExit()}
}

