"""Procedural audio forge for Hands of Virtue.

Synthesizes all game sound effects (.wav) and looping background music tracks
(.ogg via ffmpeg, with .wav fallback) into assets/audio/ using pure Python
standard library DSP (Karplus-Strong plucked strings, additive woodwinds,
FM bells, layered impacts, formant slime squishes, and Schroeder-style reverb).
"""

import array
import math
import os
import random
import shutil
import subprocess
import wave

ASSETS_DIR = os.path.join(os.path.dirname(__file__), "..", "assets")
AUDIO_DIR = os.path.join(ASSETS_DIR, "audio")
SAMPLE_RATE = 44100
TWO_PI = math.tau


# ---------------------------------------------------------------------------
# Core DSP & Output Utilities
# ---------------------------------------------------------------------------

def midi_to_hz(midi_note):
    return 440.0 * (2.0 ** ((midi_note - 69.0) / 12.0))


def clamp(val, lo=-1.0, hi=1.0):
    if val < lo:
        return lo
    if val > hi:
        return hi
    return val


def soft_limit(samples, drive=1.0):
    if drive == 1.0:
        return [math.tanh(s) for s in samples]
    return [math.tanh(s * drive) for s in samples]


def normalize(samples, target_peak=0.88):
    peak = 0.0
    for s in samples:
        a = abs(s)
        if a > peak:
            peak = a
    if peak < 1e-6:
        return samples
    gain = target_peak / peak
    return [s * gain for s in samples]


def apply_fades(samples, fade_in_ms=3.0, fade_out_ms=8.0):
    n = len(samples)
    fi = min(n // 2, int(SAMPLE_RATE * fade_in_ms / 1000.0))
    fo = min(n // 2, int(SAMPLE_RATE * fade_out_ms / 1000.0))
    for i in range(fi):
        samples[i] *= i / max(1, fi)
    for i in range(fo):
        samples[n - 1 - i] *= i / max(1, fo)
    return samples


def mix_into(dest, src, offset_samples=0, gain=1.0):
    n_dest = len(dest)
    n_src = len(src)
    start = int(offset_samples)
    if start >= n_dest:
        return
    i0 = max(0, -start)
    i1 = min(n_src, n_dest - start)
    for i in range(i0, i1):
        dest[start + i] += src[i] * gain


def mix_stereo(dest_l, dest_r, src, offset_samples=0, gain=1.0, pan=0.0):
    """Mix mono src into stereo buffers with constant-power panning (-1..+1)."""
    pan = clamp(pan, -1.0, 1.0)
    angle = (pan + 1.0) * (math.pi * 0.25)
    gl = math.cos(angle) * gain
    gr = math.sin(angle) * gain
    n_dest = len(dest_l)
    n_src = len(src)
    start = int(offset_samples)
    if start >= n_dest:
        return
    i0 = max(0, -start)
    i1 = min(n_src, n_dest - start)
    for i in range(i0, i1):
        v = src[i]
        idx = start + i
        dest_l[idx] += v * gl
        dest_r[idx] += v * gr


def lowpass_1p(samples, cutoff_hz):
    rc = 1.0 / (TWO_PI * max(20.0, cutoff_hz))
    dt = 1.0 / SAMPLE_RATE
    alpha = dt / (rc + dt)
    out = [0.0] * len(samples)
    y = 0.0
    for i, x in enumerate(samples):
        y += alpha * (x - y)
        out[i] = y
    return out


def highpass_1p(samples, cutoff_hz):
    rc = 1.0 / (TWO_PI * max(20.0, cutoff_hz))
    dt = 1.0 / SAMPLE_RATE
    alpha = rc / (rc + dt)
    out = [0.0] * len(samples)
    y = 0.0
    prev_x = 0.0
    for i, x in enumerate(samples):
        y = alpha * (y + x - prev_x)
        prev_x = x
        out[i] = y
    return out


def bandpass(samples, low_hz, high_hz):
    return lowpass_1p(highpass_1p(samples, low_hz), high_hz)


def add_reverb_mono(samples, wet=0.22, decay=0.45):
    delays = (1103, 1559, 2089, 2741)
    out = list(samples)
    n = len(samples)
    for idx, d in enumerate(delays):
        buf = [0.0] * n
        fb = decay * (0.92 ** idx)
        for i in range(n):
            x = samples[i]
            delayed = buf[i - d] if i >= d else 0.0
            y = x + delayed * fb
            buf[i] = y
            out[i] += delayed * (wet / len(delays))
    return out


def add_reverb_stereo(buf_l, buf_r, wet=0.24, decay=0.46):
    n = len(buf_l)
    delays_l = (1187, 1699, 2347, 3109)
    delays_r = (1259, 1783, 2441, 3229)
    out_l = list(buf_l)
    out_r = list(buf_r)
    for idx in range(len(delays_l)):
        dl = delays_l[idx]
        dr = delays_r[idx]
        fb = decay * (0.93 ** idx)
        wl = [0.0] * n
        wr = [0.0] * n
        scale = wet / len(delays_l)
        for i in range(n):
            prev_l = wl[i - dl] if i >= dl else 0.0
            prev_r = wr[i - dr] if i >= dr else 0.0
            # Subtle cross-channel diffusion
            yl = buf_l[i] + (prev_l * 0.82 + prev_r * 0.18) * fb
            yr = buf_r[i] + (prev_r * 0.82 + prev_l * 0.18) * fb
            wl[i] = yl
            wr[i] = yr
            out_l[i] += prev_l * scale
            out_r[i] += prev_r * scale
    return out_l, out_r


def wrap_loop_stereo(buf_l, buf_r, loop_samples):
    """Wrap reverb/release tail past loop_samples seamlessly onto the beginning."""
    out_l = buf_l[:loop_samples]
    out_r = buf_r[:loop_samples]
    tail_len = len(buf_l) - loop_samples
    for i in range(min(tail_len, loop_samples)):
        out_l[i] += buf_l[loop_samples + i]
        out_r[i] += buf_r[loop_samples + i]
    return out_l, out_r


def save_wav_mono(path, samples):
    pcm = array.array("h", (int(clamp(s, -1.0, 1.0) * 32767.0) for s in samples))
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())


def save_bgm(base_name, buf_l, buf_r):
    """Save stereo BGM as .ogg (via ffmpeg) for compact size, or .wav fallback."""
    peak = max(max((abs(s) for s in buf_l), default=0.0), max((abs(s) for s in buf_r), default=0.0))
    if peak > 1e-6:
        gain = 0.84 / peak
        buf_l = [math.tanh(s * gain * 1.08) * 0.92 for s in buf_l]
        buf_r = [math.tanh(s * gain * 1.08) * 0.92 for s in buf_r]

    interleaved = array.array("h")
    for l_val, r_val in zip(buf_l, buf_r):
        interleaved.append(int(clamp(l_val, -1.0, 1.0) * 32767.0))
        interleaved.append(int(clamp(r_val, -1.0, 1.0) * 32767.0))

    wav_path = os.path.join(AUDIO_DIR, f"{base_name}.wav")
    with wave.open(wav_path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(interleaved.tobytes())

    ffmpeg = shutil.which("ffmpeg")
    ogg_path = os.path.join(AUDIO_DIR, f"{base_name}.ogg")
    if ffmpeg:
        res = subprocess.run(
            [
                ffmpeg, "-y", "-loglevel", "error",
                "-i", wav_path,
                "-c:a", "libvorbis", "-q:a", "5",
                ogg_path,
            ],
            capture_output=True,
        )
        if res.returncode == 0 and os.path.exists(ogg_path):
            os.remove(wav_path)
            return ogg_path
    return wav_path


# ---------------------------------------------------------------------------
# Musical Instrument Synthesizers
# ---------------------------------------------------------------------------

def synth_pluck(freq_hz, duration, brightness=0.55, decay=0.996, rng=None, pick_pos=0.22):
    """Karplus-Strong physical-modeled medieval lute / harp / mandolin string."""
    rng = rng or random.Random(1)
    n = int(SAMPLE_RATE * duration)
    period = max(4, int(round(SAMPLE_RATE / max(30.0, freq_hz))))
    # Noise excitation shaped by pick position comb filter
    exc = [rng.uniform(-1.0, 1.0) for _ in range(period)]
    pick_delay = max(1, int(period * pick_pos))
    buf = [0.0] * period
    for i in range(period):
        buf[i] = exc[i] - 0.65 * exc[(i - pick_delay) % period]
    # Warm the excitation according to brightness
    y_lp = 0.0
    lp_a = 0.18 + 0.72 * brightness
    for i in range(period):
        y_lp += lp_a * (buf[i] - y_lp)
        buf[i] = y_lp

    out = [0.0] * n
    # Frequency-compensated decay so high notes don't ring unnaturally short
    damp = min(0.9985, decay ** (220.0 / max(80.0, freq_hz)))
    idx = 0
    for i in range(n):
        cur = buf[idx]
        nxt = buf[(idx + 1) % period]
        out[i] = cur
        buf[idx] = damp * (0.52 * cur + 0.48 * nxt)
        idx = (idx + 1) % period

    # Gentle attack & release smoothing
    rel_start = int(n * 0.82)
    rel_len = max(1, n - rel_start)
    for i in range(rel_start, n):
        out[i] *= 1.0 - (i - rel_start) / rel_len
    return apply_fades(out, fade_in_ms=1.5, fade_out_ms=6.0)


def synth_flute(freq_hz, duration, vibrato_hz=5.2, vibrato_depth=0.008, breath=0.08, rng=None):
    """Warm wooden recorder / folk flute with gentle breath transient & vibrato."""
    rng = rng or random.Random(2)
    n = int(SAMPLE_RATE * duration)
    out = [0.0] * n
    phase = 0.0
    att = int(min(0.065, duration * 0.25) * SAMPLE_RATE)
    rel = int(min(0.09, duration * 0.30) * SAMPLE_RATE)
    b_lp = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        vib = 1.0 + math.sin(TWO_PI * vibrato_hz * t) * vibrato_depth * min(1.0, t / 0.18)
        phase += TWO_PI * (freq_hz * vib) / SAMPLE_RATE
        tone = (
            0.78 * math.sin(phase)
            + 0.18 * math.sin(phase * 2.0)
            + 0.05 * math.sin(phase * 3.0)
        )
        # Breath puff strongest on attack
        noise = rng.uniform(-1.0, 1.0)
        b_lp += 0.22 * (noise - b_lp)
        b_env = breath * (1.8 * math.exp(-t * 16.0) + 0.35)
        env = 1.0
        if i < att:
            env = (i / max(1, att)) ** 0.75
        elif i > n - rel:
            env = max(0.0, (n - i) / max(1, rel))
        out[i] = (tone + b_lp * b_env) * env
    return out


def synth_cello_pad(freq_hz, duration, brightness=0.35):
    """Warm dark bowed cello / contrabass drone note."""
    n = int(SAMPLE_RATE * duration)
    out = [0.0] * n
    p1 = 0.0
    p2 = 0.0
    att = int(min(0.35, duration * 0.3) * SAMPLE_RATE)
    rel = int(min(0.45, duration * 0.35) * SAMPLE_RATE)
    for i in range(n):
        t = i / SAMPLE_RATE
        vib = 1.0 + math.sin(TWO_PI * 4.4 * t) * 0.004
        f1 = freq_hz * vib
        f2 = freq_hz * 1.003 * vib
        p1 += TWO_PI * f1 / SAMPLE_RATE
        p2 += TWO_PI * f2 / SAMPLE_RATE
        s = (
            0.60 * math.sin(p1)
            + 0.26 * math.sin(p1 * 2.0)
            + 0.14 * brightness * math.sin(p1 * 3.0)
            + 0.08 * brightness * math.sin(p1 * 4.0)
            + 0.35 * math.sin(p2)
            + 0.14 * math.sin(p2 * 2.0)
        )
        env = 1.0
        if i < att:
            env = (i / max(1, att)) ** 1.2
        elif i > n - rel:
            env = max(0.0, (n - i) / max(1, rel)) ** 1.3
        out[i] = s * env * 0.55
    return out


def synth_musicbox(freq_hz, duration):
    """Delicate melancholic celesta / music-box tine with crystalline overtones."""
    n = int(SAMPLE_RATE * duration)
    out = [0.0] * n
    for i in range(n):
        t = i / SAMPLE_RATE
        env1 = math.exp(-t * 3.4)
        env2 = math.exp(-t * 7.8)
        env3 = math.exp(-t * 18.0)
        s = (
            0.72 * math.sin(TWO_PI * freq_hz * t) * env1
            + 0.22 * math.sin(TWO_PI * freq_hz * 2.0 * t) * env2
            + 0.11 * math.sin(TWO_PI * freq_hz * 4.01 * t) * env3
            + 0.06 * math.sin(TWO_PI * freq_hz * 6.02 * t) * math.exp(-t * 32.0)
        )
        out[i] = s
    return apply_fades(out, fade_in_ms=1.2, fade_out_ms=10.0)


def synth_drum(kind="kick", rng=None):
    """Medieval bodhran / frame drum / snare / tambourine percussion."""
    rng = rng or random.Random(3)
    if kind == "kick":
        dur = 0.22
        n = int(SAMPLE_RATE * dur)
        out = [0.0] * n
        phase = 0.0
        for i in range(n):
            t = i / SAMPLE_RATE
            f = 54.0 + 96.0 * math.exp(-t * 32.0)
            phase += TWO_PI * f / SAMPLE_RATE
            body = math.sin(phase) * math.exp(-t * 14.0)
            slap = rng.uniform(-1.0, 1.0) * math.exp(-t * 95.0) * 0.28
            out[i] = body + slap
        return apply_fades(out, fade_in_ms=1.0, fade_out_ms=8.0)

    if kind == "rim":
        dur = 0.11
        n = int(SAMPLE_RATE * dur)
        out = [0.0] * n
        for i in range(n):
            t = i / SAMPLE_RATE
            wood = (
                math.sin(TWO_PI * 310.0 * t) * 0.55
                + math.sin(TWO_PI * 740.0 * t) * 0.35
                + rng.uniform(-1.0, 1.0) * 0.35
            )
            out[i] = wood * math.exp(-t * 38.0)
        return apply_fades(out, fade_in_ms=0.5, fade_out_ms=5.0)

    # tambourine / shaker
    dur = 0.09
    n = int(SAMPLE_RATE * dur)
    noise = [rng.uniform(-1.0, 1.0) for _ in range(n)]
    hp = highpass_1p(noise, 4800.0)
    out = [0.0] * n
    for i in range(n):
        t = i / SAMPLE_RATE
        jingle = (
            math.sin(TWO_PI * 6120.0 * t) * 0.22
            + math.sin(TWO_PI * 8430.0 * t) * 0.16
        )
        out[i] = (hp[i] * 0.65 + jingle) * math.exp(-t * 34.0)
    return apply_fades(out, fade_in_ms=1.0, fade_out_ms=4.0)


# ---------------------------------------------------------------------------
# Sound Effect Synthesizers (All Game Interactions)
# ---------------------------------------------------------------------------

def make_ui_hover():
    """Subtle crisp wooden-parchment tick on hover."""
    dur = 0.048
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n
    for i in range(n):
        t = i / SAMPLE_RATE
        f = 780.0 + 180.0 * math.exp(-t * 60.0)
        s = (
            0.70 * math.sin(TWO_PI * f * t)
            + 0.28 * math.sin(TWO_PI * f * 2.1 * t)
        ) * math.exp(-t * 72.0)
        out[i] = s
    return normalize(apply_fades(out, 1.0, 4.0), 0.55)


def make_ui_click():
    """Tactile leather-on-wood UI click."""
    rng = random.Random(101)
    dur = 0.075
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n
    for i in range(n):
        t = i / SAMPLE_RATE
        f = 460.0 + 340.0 * math.exp(-t * 90.0)
        wood = math.sin(TWO_PI * f * t) * math.exp(-t * 48.0)
        snap = rng.uniform(-1.0, 1.0) * math.exp(-t * 140.0) * 0.35
        out[i] = wood * 0.8 + snap
    return normalize(apply_fades(out, 0.8, 5.0), 0.72)


def make_ui_confirm():
    """Warm resonant medieval wooden-bell confirmation chord."""
    rng = random.Random(102)
    dur = 0.36
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n
    mix_into(out, make_ui_click(), 0, 0.45)
    mix_into(out, synth_pluck(midi_to_hz(69), 0.30, 0.65, 0.995, rng), 0, 0.55)
    mix_into(out, synth_pluck(midi_to_hz(76), 0.32, 0.70, 0.995, rng), int(0.035 * SAMPLE_RATE), 0.60)
    out = add_reverb_mono(out, wet=0.22, decay=0.40)
    return normalize(apply_fades(out, 1.0, 14.0), 0.80)


def make_ui_back():
    """Soft descending wooden tap for closing / backing out."""
    dur = 0.11
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        f = 420.0 * math.exp(-t * 10.0) + 180.0
        phase += TWO_PI * f / SAMPLE_RATE
        out[i] = (math.sin(phase) * 0.75 + math.sin(phase * 2.0) * 0.2) * math.exp(-t * 28.0)
    return normalize(apply_fades(out, 1.0, 8.0), 0.68)


def make_ui_deny():
    """Muted low hollow thud when clicking a locked or unaffordable item."""
    dur = 0.18
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n
    for i in range(n):
        t = i / SAMPLE_RATE
        s1 = math.sin(TWO_PI * 165.0 * t) * math.exp(-t * 24.0)
        s2 = math.sin(TWO_PI * 148.0 * t) * math.exp(-t * 22.0) if t > 0.055 else 0.0
        out[i] = s1 * 0.7 + s2 * 0.75
    return normalize(apply_fades(out, 1.5, 10.0), 0.72)


def make_start_game():
    """Dramatic low dark-fantasy bell & chord when pressing New Game."""
    rng = random.Random(103)
    dur = 1.05
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n
    for i in range(n):
        t = i / SAMPLE_RATE
        # Deep tolling bell in D
        f = midi_to_hz(50)  # D3
        bell = (
            0.55 * math.sin(TWO_PI * f * t) * math.exp(-t * 2.3)
            + 0.30 * math.sin(TWO_PI * f * 2.0 * t) * math.exp(-t * 3.4)
            + 0.18 * math.sin(TWO_PI * f * 2.98 * t) * math.exp(-t * 4.8)
            + 0.12 * math.sin(TWO_PI * f * 4.05 * t) * math.exp(-t * 7.2)
        )
        out[i] += bell * 0.65
    mix_into(out, synth_pluck(midi_to_hz(62), 0.85, 0.55, 0.996, rng), int(0.02 * SAMPLE_RATE), 0.45)
    mix_into(out, synth_pluck(midi_to_hz(69), 0.85, 0.60, 0.996, rng), int(0.07 * SAMPLE_RATE), 0.48)
    mix_into(out, synth_pluck(midi_to_hz(74), 0.85, 0.65, 0.996, rng), int(0.12 * SAMPLE_RATE), 0.52)
    out = add_reverb_mono(out, wet=0.35, decay=0.52)
    return normalize(apply_fades(out, 2.0, 40.0), 0.86)


def make_paper_sound(variant="slide"):
    """Crisp organic parchment rustle / whoosh / grip / page flip."""
    seed = {"slide": 201, "grip": 202, "dismiss": 203, "flip": 204, "scroll_open": 205, "scroll_close": 206}.get(variant, 200)
    rng = random.Random(seed)

    if variant == "grip":
        dur = 0.14
        n = int(SAMPLE_RATE * dur)
        noise = [rng.uniform(-1.0, 1.0) for _ in range(n)]
        bp = bandpass(noise, 700.0, 2600.0)
        out = [0.0] * n
        for i in range(n):
            t = i / SAMPLE_RATE
            pat = math.sin(TWO_PI * (160.0 * math.exp(-t * 14.0) + 90.0) * t) * math.exp(-t * 38.0)
            crinkle = bp[i] * math.exp(-((t - 0.045) / 0.032) ** 2) * 1.4
            out[i] = pat * 0.45 + crinkle * 0.65
        return normalize(apply_fades(out, 2.0, 10.0), 0.68)

    if variant == "flip":
        dur = 0.36
        n = int(SAMPLE_RATE * dur)
        noise = [rng.uniform(-1.0, 1.0) for _ in range(n)]
        mid_n = bandpass(noise, 1100.0, 4400.0)
        hi_n = bandpass(noise, 2600.0, 6800.0)
        out = [0.0] * n
        for i in range(n):
            t = i / SAMPLE_RATE
            # Two-stage curl: lift -> swoosh -> settle pat
            env1 = math.exp(-((t - 0.08) / 0.055) ** 2)
            env2 = math.exp(-((t - 0.21) / 0.065) ** 2)
            settle = math.sin(TWO_PI * 155.0 * t) * math.exp(-((t - 0.28) / 0.025) ** 2) * 0.22
            out[i] = mid_n[i] * (env1 * 0.8 + env2 * 1.0) + hi_n[i] * env2 * 0.55 + settle
        return normalize(apply_fades(out, 3.0, 18.0), 0.78)

    if variant in ("scroll_open", "scroll_close"):
        dur = 0.34 if variant == "scroll_open" else 0.28
        n = int(SAMPLE_RATE * dur)
        noise = [rng.uniform(-1.0, 1.0) for _ in range(n)]
        bp = bandpass(noise, 900.0, 3800.0)
        out = [0.0] * n
        for i in range(n):
            t = i / SAMPLE_RATE
            p = t / dur
            env = math.sin(p * math.pi) ** 0.8
            # Subtle wooden spindle rattle
            f_wood = (220.0 + 180.0 * p) if variant == "scroll_open" else (380.0 - 160.0 * p)
            spindle = math.sin(TWO_PI * f_wood * t) * 0.14 * env
            out[i] = bp[i] * env * 1.2 + spindle
        return normalize(apply_fades(out, 4.0, 16.0), 0.72)

    # slide / dismiss
    dur = 0.26 if variant == "slide" else 0.22
    n = int(SAMPLE_RATE * dur)
    noise = [rng.uniform(-1.0, 1.0) for _ in range(n)]
    bp = bandpass(noise, 950.0, 4200.0)
    out = [0.0] * n
    for i in range(n):
        t = i / SAMPLE_RATE
        p = t / dur
        peak_t = 0.38 if variant == "slide" else 0.28
        env = math.exp(-((p - peak_t) / 0.34) ** 2)
        out[i] = bp[i] * env
    return normalize(apply_fades(out, 3.0, 15.0), 0.72)


def make_countdown_tick(step=0):
    """3, 2, 1 countdown tones (step 0, 1, 2) with crisp woodblock + brass ping."""
    freqs = (440.0, 493.88, 587.33)  # A4, B4, D5
    f = freqs[min(2, step)]
    dur = 0.24
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n
    for i in range(n):
        t = i / SAMPLE_RATE
        wood = math.sin(TWO_PI * f * 1.5 * t) * math.exp(-t * 36.0) * 0.45
        bell = (
            math.sin(TWO_PI * f * t) * math.exp(-t * 11.0) * 0.65
            + math.sin(TWO_PI * f * 2.0 * t) * math.exp(-t * 18.0) * 0.22
        )
        out[i] = wood + bell
    out = add_reverb_mono(out, wet=0.18, decay=0.35)
    return normalize(apply_fades(out, 1.0, 12.0), 0.82)


def make_countdown_go():
    """'SMASH IT ALL!' triumphant battle horn & tavern bell chord."""
    rng = random.Random(210)
    dur = 0.68
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n
    mix_into(out, synth_drum("kick", rng), 0, 0.70)
    for note, delay, gain in ((69, 0.0, 0.50), (73, 0.02, 0.44), (76, 0.04, 0.46), (81, 0.06, 0.52)):
        f = midi_to_hz(note)
        tone = [
            (
                0.65 * math.sin(TWO_PI * f * (i / SAMPLE_RATE))
                + 0.25 * math.sin(TWO_PI * f * 2.0 * (i / SAMPLE_RATE))
                + 0.10 * math.sin(TWO_PI * f * 3.0 * (i / SAMPLE_RATE))
            ) * math.exp(-(i / SAMPLE_RATE) * 4.5)
            for i in range(int(0.56 * SAMPLE_RATE))
        ]
        mix_into(out, tone, int(delay * SAMPLE_RATE), gain)
    out = add_reverb_mono(out, wet=0.28, decay=0.45)
    return normalize(apply_fades(out, 1.5, 25.0), 0.88)


def make_punch_whiff(variant=0):
    """Crisp air whoosh + gauntlet snap when punching empty air."""
    rng = random.Random(300 + variant)
    dur = 0.14 + variant * 0.012
    n = int(SAMPLE_RATE * dur)
    noise = [rng.uniform(-1.0, 1.0) for _ in range(n)]
    lo = 380.0 + variant * 70.0
    hi = 2200.0 + variant * 280.0
    bp = bandpass(noise, lo, hi)
    out = [0.0] * n
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        p = t / dur
        env = math.sin(p * math.pi) ** 1.2 * math.exp(-t * 9.0)
        # Subtle pitched air sweep
        f = (340.0 + variant * 28.0) * (1.2 - p * 0.7)
        phase += TWO_PI * f / SAMPLE_RATE
        out[i] = bp[i] * env * 1.4 + math.sin(phase) * env * 0.22
    return normalize(apply_fades(out, 2.0, 10.0), 0.65)


def make_punch_hit(variant=0):
    """Juicy layered gauntlet smash + wet gelatinous slime squish."""
    rng = random.Random(320 + variant)
    dur = 0.19
    n = int(SAMPLE_RATE * dur)
    noise = [rng.uniform(-1.0, 1.0) for _ in range(n)]
    slap_n = bandpass(noise, 900.0, 4200.0)
    out = [0.0] * n
    p_sub = 0.0
    p_squish = 0.0
    pitch_scale = 0.92 + variant * 0.06
    for i in range(n):
        t = i / SAMPLE_RATE
        # 1. Punchy sub-bass thump
        f_sub = (58.0 + 135.0 * math.exp(-t * 48.0)) * pitch_scale
        p_sub += TWO_PI * f_sub / SAMPLE_RATE
        thump = math.sin(p_sub) * math.exp(-t * 21.0)

        # 2. Crisp leather impact slap
        slap = slap_n[i] * math.exp(-t * 68.0) * 1.35

        # 3. Wet slime squish formant (fast upward-then-down wobble)
        f_sq = (260.0 + 340.0 * math.sin(min(math.pi, t * 44.0))) * pitch_scale
        p_squish += TWO_PI * f_sq / SAMPLE_RATE
        squish = (math.sin(p_squish) + 0.35 * math.sin(p_squish * 2.0)) * math.exp(-t * 26.0) * 0.36

        out[i] = thump * 0.85 + slap * 0.60 + squish
    out = soft_limit(out, drive=1.45)
    return normalize(apply_fades(out, 0.8, 10.0), 0.88)


def make_punch_crit(variant=0):
    """Heavy crunchy critical blow + metallic golden crack."""
    rng = random.Random(340 + variant)
    dur = 0.32
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n
    mix_into(out, make_punch_hit(variant), 0, 0.85)
    noise = [rng.uniform(-1.0, 1.0) for _ in range(n)]
    crack = bandpass(noise, 1800.0, 7200.0)
    p_boom = 0.0
    base_bell = 1046.5 if variant == 0 else 1174.66
    for i in range(n):
        t = i / SAMPLE_RATE
        f_boom = 42.0 + 115.0 * math.exp(-t * 36.0)
        p_boom += TWO_PI * f_boom / SAMPLE_RATE
        boom = math.sin(p_boom) * math.exp(-t * 12.0) * 0.72
        crunch = crack[i] * math.exp(-t * 42.0) * 0.75
        ping = (
            math.sin(TWO_PI * base_bell * t) * 0.36
            + math.sin(TWO_PI * base_bell * 1.5 * t) * 0.24
        ) * math.exp(-t * 13.0)
        out[i] += boom + crunch + ping
    out = soft_limit(out, drive=1.35)
    out = add_reverb_mono(out, wet=0.16, decay=0.35)
    return normalize(apply_fades(out, 0.8, 16.0), 0.92)


def make_punch_splash():
    """Earth-shaking tremor shockwave for splash/impact-radius upgrades."""
    rng = random.Random(350)
    dur = 0.28
    n = int(SAMPLE_RATE * dur)
    noise = [rng.uniform(-1.0, 1.0) for _ in range(n)]
    rumble = lowpass_1p(noise, 340.0)
    out = [0.0] * n
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        f = 46.0 + 78.0 * math.exp(-t * 22.0)
        phase += TWO_PI * f / SAMPLE_RATE
        out[i] = (math.sin(phase) * 0.75 + rumble[i] * 1.15) * math.exp(-t * 10.5)
    return normalize(soft_limit(apply_fades(out, 1.5, 18.0), 1.3), 0.82)


def make_slime_kill(variant=0):
    """Satisfying gelatinous burst + cheerful pitch-up bubble pop."""
    rng = random.Random(360 + variant)
    dur = 0.28
    n = int(SAMPLE_RATE * dur)
    noise = [rng.uniform(-1.0, 1.0) for _ in range(n)]
    splash = bandpass(noise, 700.0, 3400.0)
    out = [0.0] * n
    p1 = 0.0
    p2 = 0.0
    mult = 0.94 + variant * 0.07
    for i in range(n):
        t = i / SAMPLE_RATE
        # Bouncy rising bubble pop
        f1 = (190.0 + 540.0 * (1.0 - math.exp(-t * 32.0))) * mult
        p1 += TWO_PI * f1 / SAMPLE_RATE
        pop = math.sin(p1) * math.exp(-t * 16.0)

        # Secondary wet droplet pop
        if t > 0.045:
            t2 = t - 0.045
            f2 = (340.0 + 480.0 * (1.0 - math.exp(-t2 * 38.0))) * mult
            p2 += TWO_PI * f2 / SAMPLE_RATE
            pop2 = math.sin(p2) * math.exp(-t2 * 22.0) * 0.55
        else:
            pop2 = 0.0

        splat = splash[i] * math.exp(-t * 24.0) * 0.65
        out[i] = pop * 0.72 + pop2 + splat
    return normalize(apply_fades(out, 1.0, 12.0), 0.86)


def make_combo_chime(tier=0):
    """Ascending pentatonic combo chime (tiers 0..7 for combos 2..9+)."""
    # A major pentatonic climbing cleanly across two octaves
    notes = (69, 71, 73, 76, 78, 81, 83, 85)
    midi = notes[min(len(notes) - 1, tier)]
    f = midi_to_hz(midi)
    dur = 0.34 if tier < 6 else 0.48
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n
    for i in range(n):
        t = i / SAMPLE_RATE
        s = (
            0.68 * math.sin(TWO_PI * f * t) * math.exp(-t * 8.0)
            + 0.24 * math.sin(TWO_PI * f * 2.0 * t) * math.exp(-t * 13.0)
            + 0.12 * math.sin(TWO_PI * f * 3.0 * t) * math.exp(-t * 20.0)
        )
        # Rainbow combo sparkle on top tiers
        if tier >= 6 and t > 0.035:
            t2 = t - 0.035
            f2 = midi_to_hz(midi + 7)
            s += 0.32 * math.sin(TWO_PI * f2 * t2) * math.exp(-t2 * 9.0)
        out[i] = s
    out = add_reverb_mono(out, wet=0.22, decay=0.38)
    return normalize(apply_fades(out, 1.0, 14.0), 0.76)


def make_combo_break():
    """Subtle downward wood/string sigh when a combo expires."""
    dur = 0.22
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        f = 340.0 * math.exp(-t * 4.5) + 120.0
        phase += TWO_PI * f / SAMPLE_RATE
        out[i] = math.sin(phase) * math.exp(-t * 11.0)
    return normalize(apply_fades(out, 2.0, 15.0), 0.56)


def make_coin_bounce(variant=0):
    """Tiny metallic coin clink when loot bounces on grass."""
    dur = 0.095
    n = int(SAMPLE_RATE * dur)
    base = 2480.0 if variant == 0 else 2840.0
    out = [0.0] * n
    for i in range(n):
        t = i / SAMPLE_RATE
        out[i] = (
            0.60 * math.sin(TWO_PI * base * t) * math.exp(-t * 42.0)
            + 0.35 * math.sin(TWO_PI * base * 1.48 * t) * math.exp(-t * 58.0)
        )
    return normalize(apply_fades(out, 0.5, 6.0), 0.48)


def make_coin_collect(tier="bronze"):
    """Bright metallic coin pickup chime tailored by bronze / silver / gold."""
    cfg = {
        "bronze": (1318.5, 1760.0, 0.16),
        "silver": (1567.98, 2093.0, 0.21),
        "gold":   (1760.0, 2637.02, 0.28),
    }[tier]
    f1, f2, dur = cfg
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n
    for i in range(n):
        t = i / SAMPLE_RATE
        s1 = (
            0.65 * math.sin(TWO_PI * f1 * t)
            + 0.25 * math.sin(TWO_PI * f1 * 2.02 * t)
        ) * math.exp(-t * 22.0)
        s2 = 0.0
        if t > 0.032:
            t2 = t - 0.032
            s2 = (
                0.70 * math.sin(TWO_PI * f2 * t2)
                + 0.22 * math.sin(TWO_PI * f2 * 2.01 * t2)
            ) * math.exp(-t2 * 14.0)
        out[i] = s1 + s2
    return normalize(apply_fades(out, 0.6, 10.0), 0.72)


def make_timer_tick(urgent=False):
    """Hourglass / mechanical clock tick during final 10 seconds."""
    dur = 0.075
    n = int(SAMPLE_RATE * dur)
    f = 1120.0 if urgent else 860.0
    out = [0.0] * n
    for i in range(n):
        t = i / SAMPLE_RATE
        tick = (
            0.65 * math.sin(TWO_PI * f * t) * math.exp(-t * 68.0)
            + 0.35 * math.sin(TWO_PI * f * 2.3 * t) * math.exp(-t * 95.0)
        )
        out[i] = tick
    return normalize(apply_fades(out, 0.5, 5.0), 0.74 if urgent else 0.58)


def make_day_end_bell():
    """Deep medieval town tower bell tolling sundown."""
    dur = 1.45
    n = int(SAMPLE_RATE * dur)
    f = midi_to_hz(57)  # A3
    out = [0.0] * n
    for i in range(n):
        t = i / SAMPLE_RATE
        s = (
            0.55 * math.sin(TWO_PI * f * t) * math.exp(-t * 1.8)
            + 0.32 * math.sin(TWO_PI * f * 2.0 * t) * math.exp(-t * 2.7)
            + 0.20 * math.sin(TWO_PI * f * 2.76 * t) * math.exp(-t * 3.9)
            + 0.14 * math.sin(TWO_PI * f * 4.07 * t) * math.exp(-t * 6.2)
            + 0.10 * math.sin(TWO_PI * f * 5.42 * t) * math.exp(-t * 11.0)
        )
        out[i] = s
    out = add_reverb_mono(out, wet=0.34, decay=0.52)
    return normalize(apply_fades(out, 1.5, 60.0), 0.86)


def make_bill_paid():
    """Warm coin-pouch clink + bright triumphant guild chord when bill is met."""
    rng = random.Random(401)
    dur = 0.88
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n
    # Coin cascade
    for idx, d in enumerate((0.0, 0.055, 0.11)):
        mix_into(out, make_coin_collect("gold" if idx == 2 else "silver"), int(d * SAMPLE_RATE), 0.42)
    # Warm major chord harp arpeggio (D4-F#4-A4-D5)
    for idx, note in enumerate((62, 66, 69, 74)):
        mix_into(out, synth_pluck(midi_to_hz(note), 0.65, 0.68, 0.996, rng), int((0.08 + idx * 0.06) * SAMPLE_RATE), 0.42)
    out = add_reverb_mono(out, wet=0.28, decay=0.45)
    return normalize(apply_fades(out, 2.0, 35.0), 0.84)


def make_bill_failed():
    """Heavy ledger thud + ominous descending minor toll on unpaid bill."""
    rng = random.Random(402)
    dur = 1.15
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n
    mix_into(out, synth_drum("kick", rng), 0, 0.80)
    for idx, note in enumerate((57, 56, 50)):  # A3 -> G#3 -> D3
        f = midi_to_hz(note)
        seg_n = int(0.65 * SAMPLE_RATE)
        seg = [
            (
                0.65 * math.sin(TWO_PI * f * (i / SAMPLE_RATE))
                + 0.25 * math.sin(TWO_PI * f * 2.0 * (i / SAMPLE_RATE))
            ) * math.exp(-(i / SAMPLE_RATE) * 3.0)
            for i in range(seg_n)
        ]
        mix_into(out, seg, int((0.04 + idx * 0.18) * SAMPLE_RATE), 0.48)
    out = add_reverb_mono(out, wet=0.35, decay=0.55)
    return normalize(apply_fades(out, 1.5, 50.0), 0.86)


def make_lady_talk(variant=0, sad=False):
    """Warm cozy RPG dialogue voice blip for Lady."""
    pitches = (330.0, 352.0, 392.0, 370.0) if not sad else (262.0, 247.0, 277.0, 233.0)
    base = pitches[variant % len(pitches)]
    dur = 0.058 if not sad else 0.072
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        p = t / dur
        # Gentle vowel-like inflection
        f = base * (0.96 + 0.09 * math.sin(p * math.pi))
        phase += TWO_PI * f / SAMPLE_RATE
        env = math.sin(p * math.pi) ** 0.7
        s = (
            0.70 * math.sin(phase)
            + 0.22 * math.sin(phase * 2.0)
            + 0.08 * math.sin(phase * 3.0)
        )
        out[i] = s * env
    return normalize(apply_fades(out, 3.0, 6.0), 0.52 if not sad else 0.44)


def make_tome_open():
    """Heavy leather hardcover opening + cascading dusty parchment fan + arcane hum."""
    rng = random.Random(501)
    dur = 0.68
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n
    # Leather thud
    mix_into(out, synth_drum("kick", rng), 0, 0.55)
    # Page fan rustle
    mix_into(out, make_paper_sound("flip"), int(0.06 * SAMPLE_RATE), 0.72)
    mix_into(out, make_paper_sound("slide"), int(0.18 * SAMPLE_RATE), 0.50)
    # Subtle arcane shimmer
    for idx, note in enumerate((62, 69, 74)):
        mix_into(out, synth_musicbox(midi_to_hz(note), 0.42), int((0.14 + idx * 0.05) * SAMPLE_RATE), 0.24)
    out = add_reverb_mono(out, wet=0.25, decay=0.42)
    return normalize(apply_fades(out, 2.0, 25.0), 0.80)


def make_tome_close():
    """Solid heavy muffled hardcover book shutting."""
    rng = random.Random(502)
    dur = 0.34
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n
    mix_into(out, make_paper_sound("dismiss"), 0, 0.42)
    mix_into(out, synth_drum("kick", rng), int(0.08 * SAMPLE_RATE), 0.85)
    mix_into(out, synth_drum("rim", rng), int(0.085 * SAMPLE_RATE), 0.35)
    out = lowpass_1p(out, 1800.0)
    return normalize(apply_fades(out, 2.0, 20.0), 0.82)


def make_node_select():
    """Arcane quill-ink tap + crystal resonance when selecting a skill node."""
    rng = random.Random(503)
    dur = 0.22
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n
    mix_into(out, make_ui_click(), 0, 0.40)
    mix_into(out, synth_musicbox(midi_to_hz(74), 0.20), int(0.008 * SAMPLE_RATE), 0.55)
    mix_into(out, synth_pluck(midi_to_hz(69), 0.18, 0.60, 0.994, rng), int(0.012 * SAMPLE_RATE), 0.35)
    return normalize(apply_fades(out, 1.0, 12.0), 0.72)


def make_upgrade_buy(keystone=False):
    """Magical quill inscription + coin clink + ascending chime arpeggio."""
    rng = random.Random(510 if not keystone else 511)
    dur = 0.65 if not keystone else 1.15
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n
    # Coin spend clink
    mix_into(out, make_coin_collect("gold"), 0, 0.45)
    if keystone:
        mix_into(out, synth_drum("kick", rng), int(0.04 * SAMPLE_RATE), 0.60)
        notes = (62, 66, 69, 74, 78, 81, 86)
        step = 0.055
    else:
        notes = (62, 69, 74, 78)
        step = 0.048
    for idx, note in enumerate(notes):
        t_off = int((0.05 + idx * step) * SAMPLE_RATE)
        mix_into(out, synth_musicbox(midi_to_hz(note), 0.55), t_off, 0.44)
        mix_into(out, synth_pluck(midi_to_hz(note - 12), 0.55, 0.65, 0.996, rng), t_off, 0.30)
    out = add_reverb_mono(out, wet=0.34 if keystone else 0.24, decay=0.52 if keystone else 0.40)
    return normalize(apply_fades(out, 1.0, 35.0), 0.88)


def make_dawn_chime():
    """Ethereal sunrise harp glissando + soft morning breeze swell."""
    rng = random.Random(601)
    dur = 2.40
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n
    # Gentle morning breeze
    noise = [rng.uniform(-1.0, 1.0) for _ in range(n)]
    breeze = bandpass(noise, 320.0, 1150.0)
    for i in range(n):
        t = i / SAMPLE_RATE
        p = t / dur
        out[i] += breeze[i] * (math.sin(p * math.pi) ** 1.4) * 0.22
    # Warm sunrise Lydian harp arpeggio (D4 E4 F#4 G#4 A4 B4 D5 F#5 A5)
    notes = (62, 64, 66, 69, 71, 74, 76, 78, 81)
    for idx, note in enumerate(notes):
        t_off = int((0.18 + idx * 0.13) * SAMPLE_RATE)
        mix_into(out, synth_pluck(midi_to_hz(note), 1.15, 0.65, 0.997, rng), t_off, 0.34)
    # Soft morning flute note
    mix_into(out, synth_flute(midi_to_hz(78), 1.05, rng=rng), int(1.05 * SAMPLE_RATE), 0.24)
    out = add_reverb_mono(out, wet=0.38, decay=0.55)
    return normalize(apply_fades(out, 25.0, 120.0), 0.80)


def make_footstep(variant=0):
    """Soft wooden tavern floorboard footstep for Lady's eviction walk-in."""
    rng = random.Random(700 + variant)
    dur = 0.09
    n = int(SAMPLE_RATE * dur)
    noise = [rng.uniform(-1.0, 1.0) for _ in range(n)]
    creak = bandpass(noise, 240.0, 1200.0)
    f = 115.0 + variant * 18.0
    out = [0.0] * n
    for i in range(n):
        t = i / SAMPLE_RATE
        thud = math.sin(TWO_PI * f * t) * math.exp(-t * 36.0)
        out[i] = thud * 0.65 + creak[i] * math.exp(-t * 48.0) * 0.65
    return normalize(apply_fades(out, 1.0, 8.0), 0.56)


def make_door_close():
    """Heavy wooden tavern back door shutting before the rainy alley."""
    rng = random.Random(710)
    dur = 0.42
    n = int(SAMPLE_RATE * dur)
    noise = [rng.uniform(-1.0, 1.0) for _ in range(n)]
    wood = bandpass(noise, 180.0, 1400.0)
    out = [0.0] * n
    mix_into(out, synth_drum("kick", rng), int(0.04 * SAMPLE_RATE), 0.88)
    for i in range(n):
        t = i / SAMPLE_RATE
        latch = math.sin(TWO_PI * 520.0 * t) * math.exp(-((t - 0.02) / 0.014) ** 2) * 0.32
        slam = wood[i] * math.exp(-((t - 0.06) / 0.055) ** 2) * 1.1
        out[i] += latch + slam
    out = add_reverb_mono(out, wet=0.22, decay=0.40)
    return normalize(apply_fades(out, 2.0, 25.0), 0.82)


# ---------------------------------------------------------------------------
# Background Music (BGM) Track Composers — Seamless Loops!
# ---------------------------------------------------------------------------

def compose_bgm_title():
    """Dark painterly forest & Old Gods title screen theme (D Aeolian, 76 BPM, 8 bars)."""
    rng = random.Random(1001)
    bpm = 76.0
    beat = 60.0 / bpm
    bars = 8
    beats_per_bar = 4
    total_beats = bars * beats_per_bar
    loop_samples = int(round(total_beats * beat * SAMPLE_RATE))
    tail_samples = int(round(2.5 * SAMPLE_RATE))
    buf_l = [0.0] * (loop_samples + tail_samples)
    buf_r = [0.0] * (loop_samples + tail_samples)

    # Chord progression (8 bars): Dm - Bb - C - Dm | Dm - Gm - Am - Dm
    chords = [
        (38, (50, 57, 62, 65)),  # Dm
        (34, (46, 53, 58, 62)),  # Bb
        (36, (48, 55, 60, 64)),  # C
        (38, (50, 57, 62, 65)),  # Dm
        (38, (50, 57, 62, 65)),  # Dm
        (43, (50, 55, 58, 62)),  # Gm
        (45, (48, 52, 57, 60)),  # Am
        (38, (50, 57, 62, 65)),  # Dm
    ]

    # Deep cello/contrabass drones + lute arpeggios
    arp_pattern = (0, 1, 2, 3, 2, 1, 3, 2)
    for bar_i, (bass_n, chord_notes) in enumerate(chords):
        bar_off = int(bar_i * beats_per_bar * beat * SAMPLE_RATE)
        drone = synth_cello_pad(midi_to_hz(bass_n), beats_per_bar * beat * 1.05, brightness=0.30)
        mix_stereo(buf_l, buf_r, drone, bar_off, gain=0.42, pan=-0.12)
        fifth = synth_cello_pad(midi_to_hz(bass_n + 7), beats_per_bar * beat * 1.05, brightness=0.22)
        mix_stereo(buf_l, buf_r, fifth, bar_off, gain=0.20, pan=0.14)

        for step_i, deg in enumerate(arp_pattern):
            note = chord_notes[deg]
            t_s = bar_off + int(step_i * 0.5 * beat * SAMPLE_RATE)
            pl = synth_pluck(midi_to_hz(note), 1.35, brightness=0.45, decay=0.9965, rng=rng)
            mix_stereo(buf_l, buf_r, pl, t_s, gain=0.28, pan=-0.35 + (step_i % 4) * 0.22)

        # Distant haunting bell on bar 0 and bar 4
        if bar_i in (0, 4):
            bell = synth_musicbox(midi_to_hz(74), 2.2)
            mix_stereo(buf_l, buf_r, bell, bar_off, gain=0.18, pan=0.30)

    # Haunting hollow flute melody over the dark forest
    melody = [
        (2.0, 69, 1.5), (3.5, 67, 0.5),
        (4.0, 65, 2.0), (6.0, 62, 1.5),
        (8.0, 64, 1.5), (9.5, 65, 0.5), (10.0, 67, 1.8),
        (12.0, 69, 3.0),
        (18.0, 74, 1.5), (19.5, 72, 0.5),
        (20.0, 70, 1.5), (21.5, 69, 0.5), (22.0, 67, 1.8),
        (24.0, 69, 1.5), (25.5, 67, 0.5), (26.0, 64, 1.8),
        (28.0, 62, 3.2),
    ]
    for b_pos, note, b_len in melody:
        off = int(b_pos * beat * SAMPLE_RATE)
        fl = synth_flute(midi_to_hz(note), b_len * beat, vibrato_hz=4.8, vibrato_depth=0.010, breath=0.11, rng=rng)
        mix_stereo(buf_l, buf_r, fl, off, gain=0.24, pan=0.18)

    buf_l, buf_r = add_reverb_stereo(buf_l, buf_r, wet=0.36, decay=0.52)
    return wrap_loop_stereo(buf_l, buf_r, loop_samples)


def compose_bgm_battle():
    """Energetic medieval-arcade brawler adventure theme (A Dorian, 128 BPM, 16 bars)."""
    rng = random.Random(1002)
    bpm = 128.0
    beat = 60.0 / bpm
    bars = 16
    beats_per_bar = 4
    total_beats = bars * beats_per_bar
    loop_samples = int(round(total_beats * beat * SAMPLE_RATE))
    tail_samples = int(round(2.0 * SAMPLE_RATE))
    buf_l = [0.0] * (loop_samples + tail_samples)
    buf_r = [0.0] * (loop_samples + tail_samples)

    kick = synth_drum("kick", rng)
    rim = synth_drum("rim", rng)
    tamb = synth_drum("tamb", rng)

    # 16-bar heroic folk-arcade progression (A Dorian: Am - G - D - Am | Am - C - G - Em ...)
    prog = [
        (45, (57, 60, 64)),  # Am
        (43, (55, 59, 62)),  # G
        (50, (57, 62, 66)),  # D
        (45, (57, 60, 64)),  # Am
        (45, (57, 60, 64)),  # Am
        (48, (55, 60, 64)),  # C
        (43, (55, 59, 62)),  # G
        (40, (52, 55, 59)),  # Em
        (45, (57, 60, 64)),  # Am
        (50, (57, 62, 66)),  # D
        (43, (55, 59, 62)),  # G
        (48, (55, 60, 64)),  # C
        (50, (57, 62, 66)),  # D
        (45, (57, 60, 64)),  # Am
        (43, (55, 59, 62)),  # G
        (40, (52, 59, 64)),  # E5/Em turnaround
    ]

    for bar_i, (bass_n, chord) in enumerate(prog):
        b0 = bar_i * beats_per_bar
        # Driving medieval frame-drum & tambourine groove
        for b in range(4):
            off = int((b0 + b) * beat * SAMPLE_RATE)
            if b in (0, 2):
                mix_stereo(buf_l, buf_r, kick, off, gain=0.46, pan=0.0)
            if b in (1, 3):
                mix_stereo(buf_l, buf_r, rim, off, gain=0.30, pan=0.14)
            # Off-beat tambourine bounce
            off_half = int((b0 + b + 0.5) * beat * SAMPLE_RATE)
            mix_stereo(buf_l, buf_r, tamb, off_half, gain=0.20, pan=-0.22)
        if bar_i % 4 == 3:
            mix_stereo(buf_l, buf_r, kick, int((b0 + 3.5) * beat * SAMPLE_RATE), gain=0.38, pan=0.0)

        # Bouncy pizzicato bassline
        for b, note_off in ((0.0, 0), (1.5, 7), (2.0, 0), (3.0, 7 if bar_i % 2 == 0 else 5)):
            off = int((b0 + b) * beat * SAMPLE_RATE)
            bass = synth_pluck(midi_to_hz(bass_n + note_off), 0.45, brightness=0.34, decay=0.992, rng=rng)
            mix_stereo(buf_l, buf_r, bass, off, gain=0.44, pan=-0.08)

        # Crisp strummed mandolin/lute 8th-note chop
        pat = (0, 2, 1, 2, 0, 2, 1, 2)
        for s_i, ci in enumerate(pat):
            off = int((b0 + s_i * 0.5) * beat * SAMPLE_RATE)
            n_val = chord[ci] + (12 if s_i % 4 == 3 else 0)
            lute = synth_pluck(midi_to_hz(n_val), 0.36, brightness=0.68, decay=0.994, rng=rng)
            mix_stereo(buf_l, buf_r, lute, off, gain=0.22 if s_i % 2 == 0 else 0.16, pan=-0.38)

    # Catchy heroic folk-brawler flute & bright lute lead melody
    melody = [
        # Bars 1-4
        (0.0, 69, 0.5), (0.5, 72, 0.5), (1.0, 76, 1.0), (2.0, 74, 0.5), (2.5, 72, 0.5), (3.0, 71, 1.0),
        (4.0, 71, 0.5), (4.5, 74, 0.5), (5.0, 79, 1.0), (6.0, 76, 0.5), (6.5, 74, 0.5), (7.0, 71, 1.0),
        (8.0, 74, 0.5), (8.5, 76, 0.5), (9.0, 78, 1.0), (10.0, 76, 0.5), (10.5, 74, 0.5), (11.0, 72, 1.0),
        (12.0, 76, 1.5), (13.5, 74, 0.5), (14.0, 72, 0.5), (14.5, 71, 0.5), (15.0, 69, 0.8),
        # Bars 5-8
        (16.0, 69, 0.5), (16.5, 72, 0.5), (17.0, 76, 1.0), (18.0, 79, 1.0), (19.0, 76, 1.0),
        (20.0, 79, 0.5), (20.5, 81, 0.5), (21.0, 79, 1.0), (22.0, 76, 1.0), (23.0, 72, 1.0),
        (24.0, 74, 0.5), (24.5, 76, 0.5), (25.0, 74, 0.5), (25.5, 71, 0.5), (26.0, 74, 1.0), (27.0, 71, 1.0),
        (28.0, 71, 1.5), (29.5, 69, 0.5), (30.0, 67, 1.0), (31.0, 64, 0.8),
        # Bars 9-12 (B-section lift!)
        (32.0, 81, 1.0), (33.0, 79, 0.5), (33.5, 76, 0.5), (34.0, 74, 1.0), (35.0, 76, 1.0),
        (36.0, 78, 1.0), (37.0, 76, 0.5), (37.5, 74, 0.5), (38.0, 78, 1.0), (39.0, 81, 1.0),
        (40.0, 79, 1.0), (41.0, 76, 0.5), (41.5, 74, 0.5), (42.0, 71, 1.0), (43.0, 74, 1.0),
        (44.0, 76, 1.5), (45.5, 74, 0.5), (46.0, 72, 1.0), (47.0, 76, 1.0),
        # Bars 13-16 (climactic return)
        (48.0, 78, 0.5), (48.5, 81, 0.5), (49.0, 78, 1.0), (50.0, 76, 0.5), (50.5, 74, 0.5), (51.0, 72, 1.0),
        (52.0, 76, 0.5), (52.5, 74, 0.5), (53.0, 72, 0.5), (53.5, 71, 0.5), (54.0, 69, 1.0), (55.0, 72, 1.0),
        (56.0, 74, 0.5), (56.5, 76, 0.5), (57.0, 74, 1.0), (58.0, 71, 1.0), (59.0, 74, 1.0),
        (60.0, 76, 1.5), (61.5, 74, 0.5), (62.0, 71, 1.0), (63.0, 69, 0.9),
    ]
    for b_pos, note, b_len in melody:
        off = int(b_pos * beat * SAMPLE_RATE)
        fl = synth_flute(midi_to_hz(note), b_len * beat * 0.95, vibrato_hz=5.8, vibrato_depth=0.007, breath=0.06, rng=rng)
        mix_stereo(buf_l, buf_r, fl, off, gain=0.28, pan=0.22)
        # Double melody softly with plucked mandolin for crisp arcade punch
        md = synth_pluck(midi_to_hz(note), max(0.25, b_len * beat), brightness=0.72, decay=0.994, rng=rng)
        mix_stereo(buf_l, buf_r, md, off, gain=0.14, pan=0.35)

    buf_l, buf_r = add_reverb_stereo(buf_l, buf_r, wet=0.20, decay=0.38)
    return wrap_loop_stereo(buf_l, buf_r, loop_samples)


def compose_bgm_guild():
    """Cozy torchlit medieval tavern waltz (G Major / E Minor, 108 BPM in 3/4, 16 bars)."""
    rng = random.Random(1003)
    bpm = 108.0
    beat = 60.0 / bpm
    bars = 16
    beats_per_bar = 3  # Classic warm tavern waltz!
    total_beats = bars * beats_per_bar
    loop_samples = int(round(total_beats * beat * SAMPLE_RATE))
    tail_samples = int(round(2.5 * SAMPLE_RATE))
    buf_l = [0.0] * (loop_samples + tail_samples)
    buf_r = [0.0] * (loop_samples + tail_samples)

    # Cozy hearthside 16-bar waltz progression
    prog = [
        (43, (55, 59, 62)),  # G
        (43, (55, 59, 62)),  # G
        (48, (55, 60, 64)),  # C
        (50, (57, 62, 66)),  # D
        (40, (55, 59, 64)),  # Em
        (47, (54, 59, 62)),  # Bm
        (48, (55, 60, 64)),  # C
        (50, (57, 60, 66)),  # D7
        (43, (55, 59, 62)),  # G
        (40, (55, 59, 64)),  # Em
        (45, (57, 60, 64)),  # Am
        (50, (57, 62, 66)),  # D
        (48, (55, 60, 64)),  # C
        (43, (55, 59, 62)),  # G
        (45, (57, 60, 64)),  # Am
        (50, (57, 62, 66)),  # D
    ]

    for bar_i, (bass_n, chord) in enumerate(prog):
        b0 = bar_i * beats_per_bar
        # Beat 1: warm acoustic lute bass
        off0 = int(b0 * beat * SAMPLE_RATE)
        b_pluck = synth_pluck(midi_to_hz(bass_n), 1.25, brightness=0.32, decay=0.995, rng=rng)
        mix_stereo(buf_l, buf_r, b_pluck, off0, gain=0.42, pan=-0.10)

        # Beat 2 & 3: gentle rolled lute/harp waltz chords
        for waltz_b in (1, 2):
            off_b = int((b0 + waltz_b) * beat * SAMPLE_RATE)
            for ci, note in enumerate(chord):
                strum = int(ci * 0.018 * SAMPLE_RATE)
                pl = synth_pluck(midi_to_hz(note), 0.90, brightness=0.52, decay=0.995, rng=rng)
                mix_stereo(buf_l, buf_r, pl, off_b + strum, gain=0.22 if waltz_b == 1 else 0.17, pan=-0.30 + ci * 0.14)

        # Warm soft cello harmony every 2 bars
        if bar_i % 2 == 0:
            pad = synth_cello_pad(midi_to_hz(bass_n + 12), 6.0 * beat, brightness=0.22)
            mix_stereo(buf_l, buf_r, pad, off0, gain=0.14, pan=0.18)

    # Warm inviting tavern flute & harp waltz melody
    melody = [
        (0.0, 71, 2.0), (2.0, 74, 1.0),
        (3.0, 79, 2.0), (5.0, 78, 1.0),
        (6.0, 76, 1.5), (7.5, 74, 0.5), (8.0, 72, 1.0),
        (9.0, 74, 2.5),
        (12.0, 76, 2.0), (14.0, 74, 1.0),
        (15.0, 71, 2.0), (17.0, 69, 1.0),
        (18.0, 72, 1.5), (19.5, 71, 0.5), (20.0, 69, 1.0),
        (21.0, 69, 2.5),
        (24.0, 71, 2.0), (26.0, 74, 1.0),
        (27.0, 76, 2.0), (29.0, 79, 1.0),
        (30.0, 81, 1.5), (31.5, 79, 0.5), (32.0, 76, 1.0),
        (33.0, 74, 2.5),
        (36.0, 76, 1.5), (37.5, 74, 0.5), (38.0, 72, 1.0),
        (39.0, 71, 2.0), (41.0, 67, 1.0),
        (42.0, 69, 1.5), (43.5, 71, 0.5), (44.0, 72, 1.0),
        (45.0, 74, 2.5),
    ]
    for b_pos, note, b_len in melody:
        off = int(b_pos * beat * SAMPLE_RATE)
        fl = synth_flute(midi_to_hz(note), b_len * beat, vibrato_hz=5.0, vibrato_depth=0.008, breath=0.07, rng=rng)
        mix_stereo(buf_l, buf_r, fl, off, gain=0.25, pan=0.20)
        # Gentle musicbox twinkle on strong bar downbeats
        if abs(b_pos % 6.0) < 0.01:
            mb = synth_musicbox(midi_to_hz(note + 12), 1.4)
            mix_stereo(buf_l, buf_r, mb, off, gain=0.10, pan=0.35)

    buf_l, buf_r = add_reverb_stereo(buf_l, buf_r, wet=0.28, decay=0.45)
    return wrap_loop_stereo(buf_l, buf_r, loop_samples)


def compose_bgm_gameover():
    """Melancholic rainy-alley music box + soft strings + gentle rain ambience (D Minor, 70 BPM, 8 bars)."""
    rng = random.Random(1004)
    bpm = 70.0
    beat = 60.0 / bpm
    bars = 8
    beats_per_bar = 4
    total_beats = bars * beats_per_bar
    loop_samples = int(round(total_beats * beat * SAMPLE_RATE))
    tail_samples = int(round(2.5 * SAMPLE_RATE))
    n_total = loop_samples + tail_samples
    buf_l = [0.0] * n_total
    buf_r = [0.0] * n_total

    # Soft steady rainy alley texture (stereo filtered pink-ish rain)
    rain_l = lowpass_1p(highpass_1p([rng.uniform(-1.0, 1.0) for _ in range(loop_samples)], 480.0), 4200.0)
    rain_r = lowpass_1p(highpass_1p([rng.uniform(-1.0, 1.0) for _ in range(loop_samples)], 480.0), 4200.0)
    for i in range(loop_samples):
        buf_l[i] += rain_l[i] * 0.16
        buf_r[i] += rain_r[i] * 0.16

    # Gentle occasional raindrop plinks
    for _ in range(34):
        drop_off = rng.randint(0, loop_samples - 4000)
        df = rng.uniform(1100.0, 2400.0)
        dn = int(0.035 * SAMPLE_RATE)
        drop = [math.sin(TWO_PI * df * (i / SAMPLE_RATE)) * math.exp(-(i / SAMPLE_RATE) * 95.0) for i in range(dn)]
        mix_stereo(buf_l, buf_r, drop, drop_off, gain=0.045, pan=rng.uniform(-0.85, 0.85))

    # Sad descending bass & soft strings: Dm - C - Bb - A7 | Gm - Dm - E7/Bb - A7
    chords = [
        (38, (50, 57, 65)),  # Dm
        (36, (48, 55, 64)),  # C
        (34, (46, 53, 62)),  # Bb
        (33, (45, 52, 61)),  # A
        (43, (50, 55, 58)),  # Gm
        (38, (50, 57, 62)),  # Dm
        (34, (46, 53, 58)),  # Bb
        (33, (45, 52, 61)),  # A
    ]
    for bar_i, (bass_n, chord) in enumerate(chords):
        off = int(bar_i * beats_per_bar * beat * SAMPLE_RATE)
        pad = synth_cello_pad(midi_to_hz(bass_n), beats_per_bar * beat * 1.08, brightness=0.18)
        mix_stereo(buf_l, buf_r, pad, off, gain=0.30, pan=-0.10)
        for ci, note in enumerate(chord):
            off_n = off + int(ci * beat * SAMPLE_RATE)
            mb = synth_musicbox(midi_to_hz(note + 12), 1.8)
            mix_stereo(buf_l, buf_r, mb, off_n, gain=0.16, pan=-0.28 + ci * 0.28)

    # Fragile, wistful music-box melody
    melody = [
        (0.0, 74), (1.5, 77), (2.0, 76), (3.0, 74),
        (4.0, 72), (6.0, 69),
        (8.0, 70), (9.5, 72), (10.0, 70), (11.0, 69),
        (12.0, 69), (14.0, 67), (15.0, 64),
        (16.0, 67), (17.5, 70), (18.0, 69), (19.0, 67),
        (20.0, 65), (22.0, 62),
        (24.0, 65), (25.5, 67), (26.0, 69), (27.0, 65),
        (28.0, 64), (30.0, 61),
    ]
    for b_pos, note in melody:
        off = int(b_pos * beat * SAMPLE_RATE)
        mb = synth_musicbox(midi_to_hz(note), 2.1)
        mix_stereo(buf_l, buf_r, mb, off, gain=0.32, pan=0.14)

    buf_l, buf_r = add_reverb_stereo(buf_l, buf_r, wet=0.38, decay=0.54)
    return wrap_loop_stereo(buf_l, buf_r, loop_samples)


# ---------------------------------------------------------------------------
# Main Forge Runner
# ---------------------------------------------------------------------------

def generate_all_audio():
    os.makedirs(AUDIO_DIR, exist_ok=True)

    sfx_specs = {
        # UI & Menus
        "ui_hover": make_ui_hover(),
        "ui_click": make_ui_click(),
        "ui_confirm": make_ui_confirm(),
        "ui_back": make_ui_back(),
        "ui_deny": make_ui_deny(),
        "start_game": make_start_game(),

        # Parchment / Scrolls / Tome
        "paper_slide": make_paper_sound("slide"),
        "paper_grip": make_paper_sound("grip"),
        "paper_dismiss": make_paper_sound("dismiss"),
        "page_flip": make_paper_sound("flip"),
        "scroll_open": make_paper_sound("scroll_open"),
        "scroll_close": make_paper_sound("scroll_close"),
        "tome_open": make_tome_open(),
        "tome_close": make_tome_close(),
        "node_select": make_node_select(),
        "upgrade_buy": make_upgrade_buy(keystone=False),
        "upgrade_keystone": make_upgrade_buy(keystone=True),

        # Round Intro Countdown
        "countdown_0": make_countdown_tick(0),
        "countdown_1": make_countdown_tick(1),
        "countdown_2": make_countdown_tick(2),
        "countdown_go": make_countdown_go(),

        # Combat Punches & Impacts (multi-variant for organic arcade feel)
        "punch_whiff_0": make_punch_whiff(0),
        "punch_whiff_1": make_punch_whiff(1),
        "punch_whiff_2": make_punch_whiff(2),
        "punch_hit_0": make_punch_hit(0),
        "punch_hit_1": make_punch_hit(1),
        "punch_hit_2": make_punch_hit(2),
        "punch_hit_3": make_punch_hit(3),
        "punch_crit_0": make_punch_crit(0),
        "punch_crit_1": make_punch_crit(1),
        "punch_splash": make_punch_splash(),

        # Slime Kills & Combo Escalation
        "slime_kill_0": make_slime_kill(0),
        "slime_kill_1": make_slime_kill(1),
        "slime_kill_2": make_slime_kill(2),
        "combo_0": make_combo_chime(0),
        "combo_1": make_combo_chime(1),
        "combo_2": make_combo_chime(2),
        "combo_3": make_combo_chime(3),
        "combo_4": make_combo_chime(4),
        "combo_5": make_combo_chime(5),
        "combo_6": make_combo_chime(6),
        "combo_7": make_combo_chime(7),
        "combo_break": make_combo_break(),

        # Loot & Coins
        "coin_bounce_0": make_coin_bounce(0),
        "coin_bounce_1": make_coin_bounce(1),
        "coin_bronze": make_coin_collect("bronze"),
        "coin_silver": make_coin_collect("silver"),
        "coin_gold": make_coin_collect("gold"),

        # Timer, Day End, Dawn, & Settlement
        "timer_tick": make_timer_tick(urgent=False),
        "timer_urgent": make_timer_tick(urgent=True),
        "day_end_bell": make_day_end_bell(),
        "bill_paid": make_bill_paid(),
        "bill_failed": make_bill_failed(),
        "dawn_chime": make_dawn_chime(),

        # Lady Dialogue & Eviction Cutscene
        "lady_talk_0": make_lady_talk(0, sad=False),
        "lady_talk_1": make_lady_talk(1, sad=False),
        "lady_talk_2": make_lady_talk(2, sad=False),
        "lady_talk_3": make_lady_talk(3, sad=False),
        "lady_sad_0": make_lady_talk(0, sad=True),
        "lady_sad_1": make_lady_talk(1, sad=True),
        "lady_sad_2": make_lady_talk(2, sad=True),
        "lady_sad_3": make_lady_talk(3, sad=True),
        "footstep_0": make_footstep(0),
        "footstep_1": make_footstep(1),
        "door_close": make_door_close(),
    }

    for name, samples in sfx_specs.items():
        path = os.path.join(AUDIO_DIR, f"{name}.wav")
        save_wav_mono(path, samples)
    print(f"Forged {len(sfx_specs)} SFX files in {AUDIO_DIR}")

    bgm_tracks = {
        "bgm_title": compose_bgm_title,
        "bgm_battle": compose_bgm_battle,
        "bgm_guild": compose_bgm_guild,
        "bgm_gameover": compose_bgm_gameover,
    }
    for name, composer in bgm_tracks.items():
        buf_l, buf_r = composer()
        out_path = save_bgm(name, buf_l, buf_r)
        print(f"Forged BGM: {os.path.basename(out_path)}")


if __name__ == "__main__":
    generate_all_audio()
