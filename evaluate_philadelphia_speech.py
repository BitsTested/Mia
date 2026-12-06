"""Separate Philadelphia regional coverage, not a repeat of previous tests.
VCTK 0.92 (Yamagishi, Veaux, MacDonald 2019, DOI 10.7488/ds/2645)
CC BY 4.0. Source corpus metadata identifies p305 as Philadelphia.
No private audio, no speaker identity inference, no training.
"""
import json
from pathlib import Path
import re
import sys
import pyarrow.parquet as pq
from huggingface_hub import HfApi,HfFileSystem,snapshot_download
from evaluate_asr_candidates import ROOT,MODELS,MODEL_CACHE,add,noise,normalize,words,NEG,NUM,sha,log

REPO="thelarryproject/vctk-normalized-asr"
def prepare():
    ROOT.mkdir(exist_ok=True)
    api=HfApi();info=api.dataset_info(REPO,files_metadata=True)
    assert info.card_data.license=="cc-by-4.0"
    rev=info.sha
    files=sorted(s.rfilename for s in info.siblings if s.rfilename.startswith("train/") and s.rfilename.endswith(".parquet"))
    assert files
    fs=HfFileSystem()
    selected={}
    rows=[]
    # Use only metadata columns with range reads, never download all audio.
    # Pick the first complete short quantity and negation sentences for p305.
    for file in files:
        path=f"datasets/{REPO}@{rev}/{file}"
        with fs.open(path,"rb",block_size=1024*1024) as stream:
            pf=pq.ParquetFile(stream)
            for group in range(pf.num_row_groups):
                metadata=pf.read_row_group(group,columns=["speaker_id","id","text_original","duration_s"]).to_pylist()
                targets=[]
                for i,r in enumerate(metadata):
                    if r["speaker_id"]!="p305" or not 1<=r["duration_s"]<=15:continue
                    ref=r["text_original"]; n=normalize(ref,"en")
                    for kind,pat in (("quantity",NUM["en"]),("negation",NEG["en"])):
                        if kind not in selected and 3<=len(words(ref))<=25 and re.search(pat,n):
                            targets.append((i,r,kind))
                if not targets:continue
                aud=pf.read_row_group(group,columns=["audio"])
                for i,r,kind in targets:
                    if kind in selected or r["id"] in [x["source_id"] for x in rows]:continue
                    data=aud["audio"][i].as_py()
                    if not data or not data.get("bytes"):continue
                    p=ROOT/(r["id"]+".flac");p.write_bytes(data["bytes"])
                    selected[kind]=add(rows,"philly_"+kind,p,r["text_original"],"en","regional",
                        {"source_dataset":"https://huggingface.co/datasets/"+REPO,
                         "source_original":"https://doi.org/10.7488/ds/2645","revision":rev,"shard":file,
                         "row_group":group,"row_in_group":i,"source_id":r["id"],
                         "license":"CC-BY-4.0","speaker_basis":"VCTK p305, American, Philadelphia; corpus metadata",
                         "metadata_crosscheck":"https://huggingface.co/NeuML/vctk-vits-onnx/blob/3d735e16a85743b1303834896b84bd2ca02a9a4a/README.md"})
                del aud
                if len(selected)==2:break
        if len(selected)==2:break
    assert len(selected)==2,"No complete Philadelphia pair found"
    for row in list(rows):noise(rows,row)
    (ROOT/"manifest.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2))
    for name,(repo,rev,expected) in MODELS.items():
        p=Path(snapshot_download(repo_id=repo,revision=rev,cache_dir=str(MODEL_CACHE)))
        assert p.name==rev and sha(p/"model.bin")==expected
        log("pinned_whisper",{"model":name,"revision":rev,"sha256":expected})
if __name__=="__main__":prepare()
