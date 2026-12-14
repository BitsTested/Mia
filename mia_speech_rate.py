"""Pitch-preserving time compression for local, uncompressed speech WAVs."""
from array import array
from io import BytesIO
import sys
import wave

PLAYBACK_RATES = {"1×":1.0,"1.5×":1.5,"2×":2.0}


def faster_wav(audio, rate, *, cancelled=None):
    """Advance source position faster, with correlation-aligned overlap-add."""
    if rate == 1:
        return audio
    if rate not in (1.5,2.0):
        raise ValueError("Unsupported speech playback speed.")
    cancelled = cancelled or (lambda: False)
    if cancelled():
        return None
    with wave.open(BytesIO(audio),"rb") as wav:
        channels, width, hz, count, _, _ = wav.getparams()
        if channels not in (1,2) or width != 2 or hz < 8000 or not count:
            raise ValueError("Unsupported speech PCM.")
        pcm = array("h")
        pcm.frombytes(wav.readframes(count))
    if sys.byteorder != "little":
        pcm.byteswap()
    if len(pcm) != count*channels:
        raise ValueError("Incomplete speech PCM.")

    # Frames remain at the source sample rate. Select a nearby pitch-aligned
    # splice independently of the nominal time advance, so offsets cannot drift.
    target = max(1,round(count/rate))
    hop = min(max(1,round(hz*.020)),max(1,count//2))
    sample_step = max(1,round(hz*.0005))
    span = round(hz*.006)
    output = pcm[:2*hop*channels]
    taper = tuple(i/hop for i in range(hop))
    for at in range(hop,target-hop,hop):
        if cancelled():
            return None
        nominal = min(count-2*hop,round(at*rate))
        start = max(0,nominal-span)
        end = min(count-2*hop,nominal+span)
        out_index = at*channels
        probes = [(offset*channels,output[out_index+offset*channels])
                  for offset in range(0,hop,sample_step)]
        best = nominal
        best_cost = None
        for trial in range(start,end+1,max(1,sample_step//3)):
            src = trial*channels
            dot = energy = 0
            for offset, sample in probes:
                value = pcm[src+offset]
                dot += sample*value
                energy += value*value
            # Normalize the candidate energy. Prefer the nearest splice for
            # effectively identical correlation, including silence.
            score = dot / max(1,energy)**.5
            cost = (score,-abs(trial-nominal))
            if best_cost is None or cost > best_cost:
                best, best_cost = trial, cost
        src_index = best*channels
        for offset, weight in enumerate(taper):
            for channel in range(channels):
                i = offset*channels+channel
                output[out_index+i] = round(output[out_index+i]*(1-weight)+pcm[src_index+i]*weight)
        output.extend(pcm[src_index+hop*channels:src_index+2*hop*channels])

    output = output[:target*channels]
    if sys.byteorder != "little":
        output.byteswap()
    result = BytesIO()
    with wave.open(result,"wb") as wav:
        wav.setparams((channels,2,hz,0,"NONE","not compressed"))
        wav.writeframes(output.tobytes())
    return result.getvalue()
