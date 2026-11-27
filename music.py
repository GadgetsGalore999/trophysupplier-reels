import numpy as np, soundfile as sf, sys
from scipy import signal
SR = 44100; BPM = 124; DUR = float(sys.argv[2]) if len(sys.argv) > 2 else 12.0
N = int(SR * DUR); beat = 60 / BPM; out = np.zeros((N, 2))
rng = np.random.default_rng(1)
def add(sig, t, pan=0.0, g=1.0):
    i = int(t * SR); j = min(N, i + len(sig))
    if i >= N: return
    s = sig[:j - i] * g; out[i:j, 0] += s * (1 - pan) ; out[i:j, 1] += s * (1 + pan)
def env(n, a=0.005, d=0.2):
    t = np.arange(n) / SR; return np.minimum(1, t / a) * np.exp(-t / d)
def kick():
    n = int(0.35 * SR); t = np.arange(n) / SR; f = 45 + 110 * np.exp(-t * 30)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, .001, .14)
def clap():
    n = int(0.25 * SR); x = rng.standard_normal(n); b, a = signal.butter(2, [900, 3500], 'band', fs=SR)
    return signal.lfilter(b, a, x) * env(n, .001, .07) * 1.4
def hat():
    n = int(0.06 * SR); x = rng.standard_normal(n); b, a = signal.butter(4, 7000, 'high', fs=SR)
    return signal.lfilter(b, a, x) * env(n, .001, .02) * .5
def saw(f, n, det=0.0):
    t = np.arange(n) / SR; return 2 * ((t * f * (1 + det)) % 1) - 1
def lp(x, fc, o=2):
    b, a = signal.butter(o, fc, 'low', fs=SR); return signal.lfilter(b, a, x)
def note(m): return 440 * 2 ** ((m - 69) / 12)
chords = [[60, 64, 67], [55, 59, 62], [57, 60, 64], [53, 57, 60]]  # C G Am F
roots = [36, 43, 45, 41]
bar = 4 * beat; nbars = int(np.ceil(DUR / bar))
for b_ in range(nbars):
    ch = chords[b_ % 4]; r = roots[b_ % 4]; t0 = b_ * bar
    # pad
    n = int(bar * SR); pad = sum(saw(note(m), n, d) for m in ch for d in (-.004, .004))
    pad = lp(pad, 1400) * np.minimum(1, np.arange(n) / (0.15 * SR)) * np.minimum(1, (n - np.arange(n)) / (0.1 * SR))
    add(pad, t0, 0, .05)
    for s in range(16):  # 16ths
        t = t0 + s * beat / 4
        if s % 4 == 0: add(kick(), t, 0, .9)
        if s % 8 == 4: add(clap(), t, 0, .35)
        if s % 2 == 1: add(hat(), t, .3 if s % 4 == 1 else -.3, .5)
        if s % 2 == 0:  # bass 8ths
            n2 = int(beat / 2 * SR); add(lp(saw(note(r), n2), 500) * env(n2, .005, .12), t, 0, .35)
        m = ch[[0, 1, 2, 1][s % 4]] + 12  # pluck arp
        n3 = int(0.25 * SR); tt = np.arange(n3) / SR
        pl = signal.sawtooth(2 * np.pi * note(m) * tt, 0.5) * env(n3, .002, .09)
        add(pl, t, .4 if s % 2 else -.4, .09)
# intro fade + outro fade
fade = np.ones(N); fi = int(.3 * SR); fo = int(1.2 * SR)
fade[:fi] = np.linspace(0, 1, fi); fade[-fo:] = np.linspace(1, 0, fo)
out *= fade[:, None]; out = np.tanh(out * 1.2); out /= np.abs(out).max() / 0.85
sf.write(sys.argv[1], out, SR)
