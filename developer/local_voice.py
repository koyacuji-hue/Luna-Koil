"""Offline Windows SAPI synthesis; no network and no microphone access."""
import subprocess,base64,os
SCRIPT=r"""
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Speech
$raw=[Console]::In.ReadToEnd()
$text=[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($raw))
$synth=[System.Speech.Synthesis.SpeechSynthesizer]::new()
$ms=[IO.MemoryStream]::new()
try {
    $voices=@($synth.GetInstalledVoices() | Where-Object {$_.Enabled -and $_.VoiceInfo.Name -like '*Zira*'})
    if($voices.Count -gt 0){$synth.SelectVoice($voices[0].VoiceInfo.Name)}
    $synth.SetOutputToWaveStream($ms)
    $synth.Speak($text)
    $synth.SetOutputToNull()
    [Console]::Out.Write([Convert]::ToBase64String($ms.ToArray()))
} finally {$synth.Dispose();$ms.Dispose()}
"""
def speak(text):
    if not isinstance(text,str) or not 1<=len(text.strip())<=1000:raise ValueError('Voice text limit is 1000 characters')
    p=subprocess.run([os.path.join(os.environ['SystemRoot'],'System32','WindowsPowerShell','v1.0','powershell.exe'),'-NoProfile','-NonInteractive','-Command',SCRIPT],input=base64.b64encode(text.encode('utf-8')),capture_output=True,timeout=35,creationflags=subprocess.CREATE_NO_WINDOW)
    if p.returncode:raise RuntimeError('Local speech unavailable')
    data=base64.b64decode(p.stdout,validate=True)
    if len(data)<44 or len(data)>5000000 or data[:4]!=b'RIFF' or data[8:12]!=b'WAVE':raise ValueError('Invalid voice data')
    return dict(audio=base64.b64encode(data).decode('ascii'),bytes=len(data),provider='Windows local SAPI')
