"""Audio measures: mono, bed removal, onset search, level difference and loudness."""
import math
import re
import subprocess

import numpy as np

SR = 48000


def mono(x):
    """Return the mono signal: the channel mean of an (n, 2) array, or the input when 1-D."""
    x = np.asarray(x, dtype=np.float64)
    if x.ndim == 2:
        return x.mean(axis=1)
    return x


def best_lag(x, y, max_lag):
    """Return the lag in samples of `y` against `x`: the integer s in [-max_lag, max_lag]
    that maximises sum_i x[i] * y[i - s].

    A positive s means `y` must move s samples later to line up with `x`, so `x`
    holds the content s samples after `y` does. Inputs are 1-D (use `mono`).

    The sum is taken over the samples where both signals exist, which is the
    plain (not normalised) cross-correlation. Ties go to the smaller |s|.
    """
    n = len(x) + len(y)
    corr = np.fft.irfft(np.fft.rfft(x, n) * np.conj(np.fft.rfft(y, n)), n)
    lags = np.arange(-max_lag, max_lag + 1)
    values = corr[lags % n]
    best = int(np.argmax(values))
    return int(lags[best])


def lag_seconds(x, y, max_lag):
    """Return `best_lag(x, y, max_lag)` in seconds at 48 kHz."""
    return best_lag(x, y, max_lag) / SR


def aligned_difference(a, b, max_lag=2048):
    """Return `a - b` on mono signals after `a` is aligned to `b` within `max_lag` samples.

    The result has the length of `b` and is 0 where the aligned `a` has no sample.
    Also returns the lag used.
    """
    bm = mono(b)
    am = mono(a)
    s = best_lag(bm, am, max_lag)
    aal, valid = shift_to(am, s, len(bm))
    return np.where(valid, aal - bm, 0.0), s


def shift_to(y, s, n):
    """Return z with z[i] = y[i - s] for i in 0..n-1, zero where y has no sample, and the validity mask."""
    z = np.zeros(n)
    valid = np.zeros(n, dtype=bool)
    idx = np.arange(n) - s
    ok = (idx >= 0) & (idx < len(y))
    z[ok] = y[idx[ok]]
    valid[ok] = True
    return z, valid



def remove_bed(mix, bed):
    """Return the mix with the bed removed.

    The bed is aligned to the mix by cross-correlation within 0.1 s (4,800
    samples), one least-squares gain is fitted on the mono signals, and that
    gain times the aligned bed is subtracted from every channel of the mix.
    """
    m = mono(mix)
    b = mono(bed)
    s = best_lag(m, b, 4800)
    bal, valid = shift_to(b, s, len(m))
    denom = float(np.sum(bal[valid] ** 2))
    gain = float(np.sum(m[valid] * bal[valid]) / denom) if denom > 0 else 0.0
    aligned = gain * bal
    arr = np.asarray(mix, dtype=np.float64)
    if arr.ndim == 2:
        return arr - aligned[:, None]
    return arr - aligned


def onset(signal, asset, t_expected, search=0.25):
    """Find the asset in the signal near `t_expected` and return `(time, peak, level_db)`.

    The template is the first 0.25 s of the asset, or all of it when shorter.
    It is matched by normalised cross-correlation at start positions within
    `search` seconds of `t_expected`. `time` is the start of the best match in
    seconds, `peak` its correlation, and `level_db = 20 * log10(g)` where `g` is
    the least-squares gain of the whole asset at that position. A peak under
    0.3 means the asset was not found.
    """
    sig = mono(signal)
    ast = mono(asset)
    tlen = min(len(ast), int(round(0.25 * SR)))
    tmpl = ast[:tlen]
    e = int(round(t_expected * SR))
    span = int(round(search * SR))
    lo = max(0, e - span)
    hi = min(len(sig) - tlen, e + span)
    if hi < lo:
        raise ValueError("the search window lies outside the signal")
    seg = sig[lo:hi + tlen]
    num = np.correlate(seg, tmpl, mode="valid")
    csum = np.concatenate(([0.0], np.cumsum(seg * seg)))
    win = csum[tlen:tlen + len(num)] - csum[:len(num)]
    tnorm = math.sqrt(float(np.sum(tmpl * tmpl)))
    ncc = num / np.maximum(tnorm * np.sqrt(np.maximum(win, 0.0)), 1e-12)
    idx = int(np.argmax(ncc))
    pos = lo + idx
    peak = float(ncc[idx])
    whole = ast[:max(0, min(len(ast), len(sig) - pos))]
    piece = sig[pos:pos + len(whole)]
    denom = float(np.sum(whole * whole))
    gain = float(np.sum(piece * whole) / denom) if denom > 0 else 0.0
    level_db = 20.0 * math.log10(gain) if gain > 0 else -math.inf
    return pos / SR, peak, level_db


def diff_db(a, b, keep_out):
    """Return `20 * log10(rms(a - b) / rms(b))` over the samples outside `keep_out`.

    `a` is aligned to `b` by an integer lag within 2,048 samples, and only the
    samples where both exist are used. `keep_out` is a list of `[first, last]`
    sample windows of `b` (both included) that are left out. Equal signals give
    minus infinity.
    """
    bm = mono(b)
    am = mono(a)
    s = best_lag(bm, am, 2048)
    aal, valid = shift_to(am, s, len(bm))
    use = valid.copy()
    for first, last in keep_out:
        use[max(0, int(first)):max(0, int(last) + 1)] = False
    if not use.any():
        raise ValueError("no sample is left outside keep_out")
    diff = aal[use] - bm[use]
    ref = bm[use]
    rms_ref = math.sqrt(float(np.mean(ref * ref)))
    rms_diff = math.sqrt(float(np.mean(diff * diff)))
    if rms_diff == 0.0:
        return -math.inf
    return 20.0 * math.log10(rms_diff / rms_ref)


def loudness(path):
    """Return `{lufs, dbtp}` of `path` from ffmpeg's `ebur128=peak=true` summary."""
    proc = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-nostats", "-i", str(path),
                           "-af", "ebur128=peak=true", "-f", "null", "-"],
                          capture_output=True, text=True, check=True, stdin=subprocess.DEVNULL)
    text = proc.stderr
    integrated = re.search(r"Integrated loudness:\s*\n\s*I:\s*(-?[\d.]+|-?inf) LUFS", text)
    true_peak = re.search(r"True peak:\s*\n\s*Peak:\s*(-?[\d.]+|-?inf) dBFS", text)
    if not integrated or not true_peak:
        raise ValueError(f"no loudness summary in ffmpeg output for {path}")
    return {"lufs": float(integrated.group(1)), "dbtp": float(true_peak.group(1))}
