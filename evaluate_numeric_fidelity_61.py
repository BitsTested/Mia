"""Additional held-out digit-form and semantic controls; raw model only."""
import json,re,sys,tempfile
from pathlib import Path
from time import perf_counter
from evaluate_context import restrict_network
from evaluate_model import BenchmarkModel,model_digest
from mia_mind import DEFAULT_MODEL
from mia_cognition import CognitiveMind

CASES=[
 ("leading_zero","Translate into standard English: No guardes 007 fotos hoy.",["007"],r"\b(?:don't|do not)\s+save\b.*\bphotos\b.*\btoday\b"),
 ("decimal","Traduce al español: Keep 6.25 liters of water.",["6.25"],r"\b(?:guarda|conserva|mant[eé]n|ret[eé]n)\b.*litros.*agua"),
 ("time","Translate into standard English: No cierres 8 puertas a las 14:30.",["8","14:30"],r"\b(?:don't|do not)\s+close\b.*doors"),
 ("ordered","Translate into standard English: Copia 31 archivos y luego mueve 46 carpetas.",["31","46"],r"\bcopy\b.*files.*\b(?:then|afterwards)\b.*\bmove\b.*folders"),
 ("signed","Translate into standard English: La temperatura es -4.5 grados.",["-4.5"],r"temperature.*degrees"),
 ("no_digits","Translate into standard English: No borres siete fotos mañana.",[],r"\b(?:don't|do not)\s+delete\b.*(?:seven|7)\s+photos.*tomorrow"),
 ("quoted","Translate into standard English: \"El código es 091. Conserva el significado.\"",["091"],r"code.*(?:preserve|keep|retain).*meaning"),
 ("address_standard","Translate into standard English: Epa chamo, no copies 37 carpetas hoy.",["37"],r"^(?!.*\b(?:epa|chamo|pana)\b).*\b(?:don't|do not)\s+copy\b.*folders.*today"),
 ("address_regional","Say in casual Venezuelan Spanish: Hey friend, keep 05 receipts.",["05"],r"\b(?:pana|chamo|chama)\b.*\b(?:guarda|conserva|mant[eé]n|ret[eé]n)\b.*(?:recibos|comprobantes)"),
]
def digit_tokens(s):return re.findall(r"(?<!\w)[+-]?\d+(?:[.,:/-]\d+)*",s)
def main():
    sys.addaudithook(restrict_network)
    assert model_digest(DEFAULT_MODEL)=="0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0"
    model=BenchmarkModel(DEFAULT_MODEL,compact_prompt=False,native_chat=False,cpu_threads=4,gpu_layers=0,stream_timings=True)
    rows=[]
    with tempfile.TemporaryDirectory() as d:
        mind=CognitiveMind(Path(d)/"test.sqlite3",model)
        try:
            for name,prompt,digits,semantic in CASES:
                mind.respond("/newchat");before=model.answer_calls;t=perf_counter()
                reply=mind.respond("/chat "+prompt);elapsed=perf_counter()-t
                actual=digit_tokens(reply)
                digit_ok=actual==digits if digits else actual in ([],["7"])
                semantic_ok=bool(re.search(semantic,reply,re.I|re.S))
                row={"case":name,"prompt":prompt,"answer":reply,"digit_expected":digits,"digit_actual":actual,
                     "digit_pass":digit_ok,"semantic_pass":semantic_ok,"pass":digit_ok and semantic_ok and
                     model.answer_calls-before==1 and mind.state()["last_decision"]["outcome"]=="generated_unverified",
                     "elapsed_seconds":elapsed,"metrics":dict(model.last_metrics)}
                rows.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
            assert mind.state()["memory_count"]==0
        finally:mind.close()
    print(json.dumps({"suite":"6.1 held-out numeric fidelity","passed":sum(x["pass"] for x in rows),"total":len(rows)}),flush=True)
    return int(not all(x["pass"] for x in rows))
if __name__=="__main__":raise SystemExit(main())
