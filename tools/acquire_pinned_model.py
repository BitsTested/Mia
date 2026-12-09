"""Explicit pinned Ollama model acquisition/verification; never runs at startup."""
import argparse,hashlib,json,os,re,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from mia_runtime import locate_ollama,_local_json
from mia_acceleration import installed_digest
from mia_runtime_probe import PINNED_DIGEST,PINNED_TAG

def sha(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""):h.update(block)
    return h.hexdigest()

def verify_cache(root):
    root=Path(root)
    manifest=root/"manifests"/"registry.ollama.ai"/"library"/"qwen3"/"4b-instruct-2507-q4_K_M"
    if sha(manifest)!=PINNED_DIGEST:raise ValueError("Model manifest digest mismatch")
    data=json.loads(manifest.read_bytes())
    if not isinstance(data.get("layers"),list) or not data["layers"]:
        raise ValueError("Malformed manifest")
    entries=[data["config"],*data["layers"]]
    checked=[]
    for item in entries:
        digest=item["digest"]
        if not re.fullmatch(r"sha256:[0-9a-f]{64}",digest):raise ValueError("Invalid blob digest")
        size=item["size"]
        blob=root/"blobs"/digest.replace(":","-")
        if type(size) is not int or size<0 or blob.stat().st_size!=size or sha(blob)!=digest[7:]:
            raise ValueError("Blob integrity mismatch: "+digest)
        checked.append({"digest":digest,"bytes":size,"media_type":item.get("mediaType")})
    return {"tag":PINNED_TAG,"manifest_sha256":PINNED_DIGEST,"verified_blobs":checked}

def verify_inventory(port):
    payload=_local_json("tags",port)
    digest=installed_digest(payload)
    if digest!=PINNED_DIGEST:raise ValueError("Pinned model missing, ambiguous or mismatched")
    version=_local_json("version",port).get("version")
    if version!="0.12.11":raise ValueError("Runtime differs from pinned hosted 0.12.11")
    return {"tag":PINNED_TAG,"digest":digest,"runtime":version}

def acquire(port):
    # User must explicitly start an isolated idle server; never use default
    # application service or overwrite an existing tag.
    if port==11434:raise ValueError("Acquisition requires an explicit isolated loopback port")
    payload=_local_json("tags",port)
    if _local_json("version",port).get("version")!="0.12.11":
        raise ValueError("Expected pinned Ollama runtime")
    models=payload.get("models")
    if not isinstance(models,list) or any(not isinstance(x,dict) for x in models):
        raise ValueError("Invalid inventory")
    if any(PINNED_TAG in (x.get("name"),x.get("model")) for x in models):
        return verify_inventory(port)  # refuse mismatch without overwrite
    if _local_json("ps",port).get("models")!=[]:
        raise ValueError("Isolated engine must be idle")
    exe=locate_ollama()
    if not exe:raise ValueError("Install approved Ollama 0.12.11 first")
    subprocess.run([exe,"pull",PINNED_TAG],env=dict(os.environ,OLLAMA_HOST="127.0.0.1:"+str(port)),check=True)
    return verify_inventory(port)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("verify-cache","verify-runtime","acquire"))
    p.add_argument("--port",type=int,default=11435)
    p.add_argument("--cache-root",type=Path,default=Path(os.environ.get("OLLAMA_MODELS") or Path.home()/".ollama"/"models"))
    a=p.parse_args()
    if not 1<=a.port<=65535:p.error("Invalid port")
    if a.action=="verify-cache":out=verify_cache(a.cache_root)
    elif a.action=="verify-runtime":out=verify_inventory(a.port)
    else:
        out=acquire(a.port)
        out["cache"]=verify_cache(a.cache_root)
    print(json.dumps(out,indent=2))
if __name__=="__main__":main()
