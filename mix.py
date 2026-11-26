"""Cinematic US documentary mix: sub drops, ticks, stamps, paper snaps, and US narration (60s)."""
import os, sys, json
import numpy as np
import soundfile as sf
import soxr

LIB = os.environ.get('LIB', '/home/devuser/lemo-opuscar')
sys.path.insert(0, LIB)
from core.audio.sfx import SR, add, bp, lp, brown, noise, env_exp, norm, t_

HERE = os.path.dirname(os.path.abspath(__file__))
DUR = 60.0
N = int(round(DUR * SR))

def sub_drop(dur=1.1):
    tt = t_(dur)
    f = np.linspace(95.0, 36.0, len(tt))
    return norm(np.sin(2 * np.pi * np.cumsum(f) / SR) * env_exp(dur, 0.35)) * 0.72

def tick(dur=0.04):
    return norm(bp(noise(dur), 2200, 6000) * env_exp(dur, 0.008)) * 0.35

def stamp_thud(dur=0.22):
    tt = t_(dur)
    body = np.sin(2 * np.pi * 85 * tt) * env_exp(dur, 0.045)
    snap = bp(noise(dur), 900, 3200) * env_exp(dur, 0.015) * 0.6
    return norm(body + snap) * 0.75

def paper_snap(dur=0.14):
    return norm(bp(noise(dur), 1600, 5800) * env_exp(dur, 0.03)) * 0.45

def alarm_pulse(dur=0.45):
    tt = t_(dur)
    s = (np.sin(2 * np.pi * 520 * tt) + 0.5 * np.sin(2 * np.pi * 780 * tt)) * env_exp(dur, 0.14)
    return norm(lp(s, 2400)) * 0.38

def duck_env(vo_spans, fade=0.16, floor=0.25):
    env = np.ones(N, dtype=np.float32)
    f = int(fade * SR)
    for t0, t1 in vo_spans:
        i0, i1 = max(0, int(t0 * SR) - f), min(N, int(t1 * SR) + f)
        a0, a1 = max(0, int(t0 * SR)), min(N, int(t1 * SR))
        if a0 > i0: env[i0:a0] = np.minimum(env[i0:a0], np.linspace(1.0, floor, a0 - i0))
        env[a0:a1] = np.minimum(env[a0:a1], floor)
        if i1 > a1: env[a1:i1] = np.minimum(env[a1:i1], np.linspace(floor, 1.0, i1 - a1))
    return env

def main():
    os.makedirs(os.path.join(HERE, 'out'), exist_ok=True)
    with open(os.path.join(HERE, 'lines.json'), encoding='utf-8') as f:
        lines = json.load(f)
    vo_buf = np.zeros((N, 2), dtype=np.float32)
    vo_spans = []
    for L in lines:
        w, sr = sf.read(os.path.join(HERE, 'voices', f"{L['id']}.wav"), dtype='float32')
        if w.ndim > 1: w = w.mean(axis=1)
        if sr != SR: w = soxr.resample(w, sr, SR)
        w = norm(np.tanh(w * 1.35) / 1.35) * 0.74
        add(vo_buf, w, L['t'], gain=1.0, pan=0.0)
        vo_spans.append((L['t'], L['t'] + len(w) / SR))

    # Tension pulse bed (dark minimal pulse + low drone, ducked under voice)
    bed = np.zeros((N, 2), dtype=np.float32)
    tt = t_(DUR)
    drone = np.sin(2 * np.pi * 55.0 * tt) * 0.16 + np.sin(2 * np.pi * 110.0 * tt) * 0.06
    add(bed, drone, 0.0, gain=0.6, pan=0.0)
    for b in np.arange(0.5, 58.0, 0.5):
        if 14.5 <= b <= 15.2 or 26.5 <= b <= 27.2:
            continue
        pulse = np.sin(2 * np.pi * 55.0 * t_(0.18)) * env_exp(0.18, 0.04) * 0.25
        add(bed, pulse, float(b), gain=0.55, pan=0.0)

    fol = np.zeros((N, 2), dtype=np.float32)
    with open(os.path.join(HERE, 'events.json'), encoding='utf-8') as f:
        events = json.load(f)['ev']
    for e in events:
        et, ty = e['t'], e['type']
        if ty == 'sub_drop': add(fol, sub_drop(), et, gain=0.85, pan=0.0)
        elif ty in ('tick', 'riser_tick', 'pop', 'flow'): add(fol, tick(), et, gain=0.65, pan=0.1)
        elif ty == 'stamp': add(fol, stamp_thud(), et, gain=0.9, pan=0.0)
        elif ty in ('paper_snap', 'slash'): add(fol, paper_snap(), et, gain=0.75, pan=-0.1)
        elif ty in ('alarm', 'crash'): add(fol, alarm_pulse(), et, gain=0.7, pan=0.0)

    duck = duck_env(vo_spans)
    mix = bed * duck[:, None] + fol * 0.65 + vo_buf
    peak = np.abs(mix).max()
    if peak > 0.92: mix *= 0.92 / peak
    out = os.path.join(HERE, 'out', 'mix.wav')
    sf.write(out, mix, SR, subtype='PCM_16')
    print(f'wrote {out} ({DUR}s)')

if __name__ == '__main__':
    main()
