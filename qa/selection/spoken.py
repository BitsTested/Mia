"""Reuse the frozen six-input application pipeline under isolated, preverified model substitutions."""
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

from mia_neural_voice import ASSETS, asset_matches
from qa.selection.fetch import PINS, sha, verify
from qa.selection.run import Comparison, FROZEN, gemma, resident

PIN="ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66"
ASR={
    "config.json":"56a6d8110d311f19c8f0471e562832c7527f146b567275bfca59fcf7c184da9a",
    "model.bin":"d01c3014881c9c6f3133c182f3d2887eb6ca1c789a7538c5c007196857a0a6a9",
    "tokenizer.json":"fb7b63191e9bb045082c79fd742a3106a12c99513ab30df4a0d47fa6cb6fd0ab",
    "vocabulary.txt":"34ce3fe1c5041027b3f8d42912270993f986dbc4bb34cf27f951e34a1e453913",
}


def get(url,dest):
    subprocess.run(["curl","-fsSL","--proto","=https","--proto-redir","=https","--retry","2",
                    "--max-time","180",url,"-o",str(dest)],check=True)


def prepare(root):
    whisper=root/"models--Systran--faster-whisper-base"/"snapshots"/PIN
    whisper.mkdir(parents=True)
    for f,digest in ASR.items():
        get(f"https://huggingface.co/Systran/faster-whisper-base/resolve/{PIN}/{f}",whisper/f)
        if sha(whisper/f)!=digest:
            raise ValueError(f)
    for group in ASSETS.values():
        for f,url in group:
            get(url,root/f)
            if not asset_matches(root/f,f):
                raise ValueError(f)


def run(root,tag,output):
    from qa.rc096 import spoken_groups as lab
    subprocess.run(["git","diff","--quiet",FROZEN,"--","mia_*.py","mia_desktop.pyw"],check=True)
    model_file=root/("sha256-"+PINS[tag]["sha256"])
    def model(binary,path):
        return Comparison(binary,path,tag)

    def turn(session,*args):
        if not session.model.answer_calls:
            if tag=="gemma":
                gemma.verify(session.model)
            else:
                resident(session.model)
        return original(session,*args)

    original=lab.turn
    with patch.object(lab,'NativeModel',model),patch.object(lab,'verify',lambda p:verify(tag,p)),patch.object(lab,'turn',turn):
        lab.run(root/'llama-b13171/llama-server',model_file,root,root,output)


if __name__=="__main__":
    root=Path(sys.argv[1]).resolve()
    if len(sys.argv)==2:
        prepare(root)
    else:
        run(root,sys.argv[2],Path(sys.argv[3]))
