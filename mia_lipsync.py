"""Experimental offline Windows viseme bridge for the desktop portrait.
No transcript or synthesized audio is written to disk. CLI speech is unchanged.
"""
import base64
import json
import os
from pathlib import Path
import subprocess
import sys
import threading

# SAPI English viseme IDs grouped into four provisional art frames.
# 0=rest, 1=narrow, 2=open, 3=rounded. Other languages require hardware checks.
def mouth_frame(viseme):
    if viseme in (0,21):
        return 0
    if viseme in (3,7,8,10):
        return 3
    if viseme in (1,2,4,9,11,12):
        return 2
    if isinstance(viseme,int) and 0<=viseme<=21:
        return 1
    return 0

def parse_event(line):
    parts=line.strip().split("|")
    if len(parts)!=4 or parts[0]!="V":
        return None
    try:
        viseme,position,duration=map(int,parts[1:])
    except ValueError:
        return None
    if not (0<=viseme<=21 and 0<=position<=3600000 and 0<=duration<=30000):
        return None
    return {"id":viseme,"position_ms":position,"duration_ms":duration}

SCRIPT=r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$payload = [Console]::In.ReadToEnd() | ConvertFrom-Json
$source = @'
using System;
using System.Speech.Synthesis;
public static class MiaSpeechEvents {
    public static void Speak(string text, string language, bool prepare) {
        using (var synth = new SpeechSynthesizer()) {
            InstalledVoice selected = null;
            foreach (var voice in synth.GetInstalledVoices()) {
                if (!voice.Enabled || voice.VoiceInfo.Culture.TwoLetterISOLanguageName != language) continue;
                bool female = voice.VoiceInfo.Gender == VoiceGender.Female;
                if (female && voice.VoiceInfo.Culture.Name == "es-VE") {
                    selected = voice;
                    break;
                }
                if (selected == null || (female && selected.VoiceInfo.Gender != VoiceGender.Female)) selected = voice;
            }
            if (selected == null) throw new InvalidOperationException("No matching voice");
            synth.SelectVoice(selected.VoiceInfo.Name);
            if (prepare) {
                using (var audio = new System.IO.MemoryStream()) {
                    var format = new System.Speech.AudioFormat.SpeechAudioFormatInfo(
                        22050,System.Speech.AudioFormat.AudioBitsPerSample.Sixteen,
                        System.Speech.AudioFormat.AudioChannel.Mono);
                    synth.SetOutputToWaveStream(audio,format);
                    synth.Speak(text);
                    synth.SetOutputToNull();
                    Console.WriteLine(Convert.ToBase64String(audio.ToArray()));
                }
                return;
            }
            synth.VisemeReached += delegate(object sender, VisemeReachedEventArgs e) {
                Console.WriteLine("V|{0}|{1}|{2}", e.Viseme,
                    (long)e.AudioPosition.TotalMilliseconds, (long)e.Duration.TotalMilliseconds);
                Console.Out.Flush();
            };
            synth.SetOutputToDefaultAudioDevice();
            Console.WriteLine("BEGIN");
            Console.Out.Flush();
            synth.Speak(text);
            Console.WriteLine("END");
            Console.Out.Flush();
        }
    }
}
'@
$assembly = [System.Speech.Synthesis.SpeechSynthesizer].Assembly.Location
Add-Type -TypeDefinition $source -ReferencedAssemblies @($assembly)
[MiaSpeechEvents]::Speak([string]$payload.text,[string]$payload.language,[bool]$payload.prepare)
"""

def _speech_command():
    exe=Path(os.environ.get("SystemRoot",r"C:\Windows"))/"System32/WindowsPowerShell/v1.0/powershell.exe"
    encoded=base64.b64encode(SCRIPT.encode("utf-16le")).decode("ascii")
    return [str(exe),"-NoProfile","-NonInteractive","-EncodedCommand",encoded]


def play_windows_faster(text, language, emit, rate, stop=None, on_ready=None):
    """Render Windows speech in RAM and reuse the pitch-preserving PCM path."""
    if sys.platform!="win32" or language not in ("en","es"):
        return False
    from mia_neural_voice import run_cancellable, play_prepared
    stopped = stop.is_set if stop is not None else lambda: False
    payload = json.dumps({"text":text,"language":language,"prepare":True}).encode("ascii")
    try:
        result = run_cancellable(_speech_command(),payload,max(180,len(text)//5+60),
                                 stopped,stdout=subprocess.PIPE)
        if result is None or stopped():
            return True
        if result.returncode:
            return False
        audio = base64.b64decode(result.stdout.strip(),validate=True)
        return play_prepared({"key":(text,"Windows",language),"audio":audio,"cues":None},
                             emit=emit,on_ready=on_ready,rate=rate,stop=stop)
    except (OSError,ValueError,subprocess.SubprocessError):
        return False


def speak_with_visemes(text,language,emit,stop=None):
    from mia_voice import speak_local
    if sys.platform!="win32" or language not in ("en","es"):
        return False
    if stop is not None and stop.is_set():
        return True
    started=threading.Event()
    ended=threading.Event()
    proc=None
    reader=None
    def consume():
        try:
            for line in proc.stdout:
                marker=line.strip()
                if marker=="BEGIN":
                    started.set()
                elif marker=="END":
                    ended.set()
                elif started.is_set() and not ended.is_set():
                    event=parse_event(line)
                    if event is not None:
                        emit(event)
        except (OSError,ValueError):
            pass
    try:
        proc=subprocess.Popen(_speech_command(),
                              stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                              text=True,encoding="ascii",errors="replace",bufsize=1,
                              creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        reader=threading.Thread(target=consume,daemon=True)
        reader.start()
        try:
            proc.stdin.write(json.dumps({"text":text,"language":language},ensure_ascii=True))
            proc.stdin.close()
            if stop is None:
                proc.wait(timeout=max(180,len(text)//5+60))
            else:
                from time import monotonic
                deadline=monotonic()+max(180,len(text)//5+60)
                while proc.poll() is None:
                    if stop.wait(0.05):
                        proc.kill()
                        proc.wait()
                        break
                    if monotonic()>=deadline:
                        raise subprocess.TimeoutExpired(proc.args, max(180,len(text)//5+60))
        except (OSError,subprocess.TimeoutExpired):
            proc.kill()
            proc.wait()
        reader.join(timeout=5)
        if stop is not None and stop.is_set():
            return True
        if reader.is_alive():
            return False
        if proc.returncode==0 and ended.is_set():
            return True
    except OSError:
        pass
    finally:
        if proc is not None:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            for stream in (proc.stdin,proc.stdout):
                if stream and not stream.closed:
                    stream.close()
    # If no speech began, use the known CLI speech path. Never repeat partially
    # spoken responses after a failure; the UI will report that speech failed.
    if stop is not None and stop.is_set():
        return True
    return False if started.is_set() else speak_local(text,language,**({"stop":stop} if stop is not None else {}))
