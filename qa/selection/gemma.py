"""Gemma text-only QA. Prove token equivalence to the pinned publisher template per request."""
from hashlib import sha256
import json
from pathlib import Path
from time import monotonic

SOURCE = "https://huggingface.co/google/gemma-4-E2B-it/raw/4adf15748de9e1a0097b6274cee9c15836c41c37/chat_template.jinja"
DIGEST = "0a2c8073c878ab1da004bee933a998606537bbb62016310352c7285c3f01c5b5"

def expected(messages):
    # Restricted to the ordinary, text-only message structure in this benchmark.
    if any(m['role'] not in ('system','user','assistant') or '<|' in m['content']
           or '<turn|>' in m['content'] for m in messages):
        raise ValueError("Not plain text")
    return ''.join('<|turn>'+('model' if m['role']=='assistant' else m['role'])+'\n'
                   +m['content'].strip()+'<turn|>\n' for m in messages)+'<|turn>model\n'


def get(server, path, **body):
    encoded=json.dumps(body).encode() if body else None
    with server._http(path, monotonic()+5, encoded) as response:
        if response.status!=200:
            raise RuntimeError("Template probe failed")
        return json.loads(response.read(1<<20))


def verify(server):
    props=get(server,"/props")
    if (Path(props["model_path"])!=server.gguf or props["total_slots"]!=1
            or props["default_generation_settings"]["n_ctx"]!=2048 or props['bos_token']!='<bos>'):
        raise ValueError("Unexpected hosted model or token settings")
    template=props["chat_template"].encode()
    # A runtime can normalize its template. Record the difference separately.
    key=b"tokenizer.chat_template"+(8).to_bytes(4,"little")
    with server.gguf.open("rb") as f:
        data=f.read(64<<20)
    offset=data.find(key)
    raw=None
    if offset>=0:
        pos=offset+len(key)
        length=int.from_bytes(data[pos:pos+8],"little")
        if 0<length<1000000:
            raw=data[pos+8:pos+8+length]
    return dict(template_sha256=sha256(template).hexdigest(),publisher_sha256=DIGEST,
                gguf_template_sha256=sha256(raw).hexdigest() if raw else None,
                same=template==raw, stripped_same=bool(raw and template.strip()==raw.strip()),
                template_check="publisher text template and exact token equality per request")


def checked(server,messages,rendered):
    from jinja2.sandbox import ImmutableSandboxedEnvironment
    src=(server.binary.parent/"gemma-template").read_bytes()
    if sha256(src).hexdigest()!=DIGEST:
        raise ValueError("Wrong publisher template")
    env=ImmutableSandboxedEnvironment(trim_blocks=True,lstrip_blocks=True)
    original=env.from_string(src.decode()).render(messages=messages,add_generation_prompt=True,
        enable_thinking=False,bos_token="<bos>",eos_token="<eos>")
    source=expected(messages)
    if "<bos>"+source!=original:
        raise ValueError("Unexpected Gemma template semantics")
    def tokens(t,add):
        return get(server,"/tokenize",content=t,parse_special=True,add_special=add)["tokens"]
    target=tokens(original,False)
    if tokens(source,True)!=target or len(target)<3:
        raise ValueError("Gemma BOS mismatch")
    server.trace.update(native_match=rendered==source, token_count=len(target),
                        publisher_prompt=sha256(original.encode()).hexdigest())
    return source
