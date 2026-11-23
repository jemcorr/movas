"""ffprobe and ffmpeg readers: stream facts, decoded frames and decoded audio."""
import json
import subprocess

import numpy as np


def _run(cmd, **kw):
    """Run a command, return the completed process, and raise on a non-zero exit."""
    return subprocess.run(cmd, check=True, capture_output=True, stdin=subprocess.DEVNULL, **kw)


def probe(path):
    """Return the stream facts of the first video (and audio) stream of `path`.

    Keys: width, height, fps (the frame rate as a string `num/den`), frames
    (from `-count_frames`), video_codec, pix_fmt, codec_tag, audio_codec,
    sample_rate, channels and duration. Audio keys are None without audio.
    """
    out = _run(["ffprobe", "-v", "error", "-count_frames", "-print_format", "json",
                "-show_format", "-show_streams", str(path)]).stdout
    data = json.loads(out)
    video = next(s for s in data["streams"] if s["codec_type"] == "video")
    audio = next((s for s in data["streams"] if s["codec_type"] == "audio"), None)
    return {
        "width": int(video["width"]),
        "height": int(video["height"]),
        "fps": video["r_frame_rate"],
        "frames": int(video.get("nb_read_frames", 0)),
        "video_codec": video["codec_name"],
        "pix_fmt": video["pix_fmt"],
        "codec_tag": video.get("codec_tag_string"),
        "audio_codec": audio["codec_name"] if audio else None,
        "sample_rate": int(audio["sample_rate"]) if audio else None,
        "channels": int(audio["channels"]) if audio else None,
        "duration": float(data["format"]["duration"]),
    }


def frames(path, first, last, box=None, gray=False):
    """Yield the frames `first` to `last` (both included) as numpy arrays.

    One ffmpeg process decodes them. With `box` the frame is cropped to
    `[x0, y0, x1, y1]`. `gray` gives a full-range uint8 array of shape (h, w);
    otherwise an RGB uint8 array of shape (h, w, 3).
    """
    info = probe(path)
    if box is not None:
        x0, y0, x1, y1 = box
        width, height = x1 - x0, y1 - y0
        chain = [f"crop={width}:{height}:{x0}:{y0}"]
    else:
        width, height = info["width"], info["height"]
        chain = []
    chain.append(f"select='between(n,{first},{last})'")
    chain.append("format=gray" if gray else "format=rgb24")
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-vf", ",".join(chain),
           "-fps_mode", "passthrough", "-f", "rawvideo", "-"]
    size = width * height * (1 if gray else 3)
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            stdin=subprocess.DEVNULL)
    try:
        while True:
            buf = proc.stdout.read(size)
            if len(buf) < size:
                break
            arr = np.frombuffer(buf, dtype=np.uint8).copy()
            yield arr.reshape((height, width) if gray else (height, width, 3))
    finally:
        proc.stdout.close()
        err = proc.stderr.read()
        proc.stderr.close()
        code = proc.wait()
    if code != 0:
        raise RuntimeError(f"ffmpeg failed on {path}: {err.decode(errors='replace').strip()}")


def audio(path):
    """Return the audio of `path` as float32 with shape (n, 2) at 48 kHz."""
    out = _run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-vn", "-ac", "2",
                "-ar", "48000", "-f", "f32le", "-"]).stdout
    return np.frombuffer(out, dtype="<f4").reshape(-1, 2).copy()
