"""Mix a speech WAV with noise at a target SNR (dB); 16 kHz mono 16-bit output.

SNR is defined on ffmpeg's `volumedetect` mean volume over the whole file: the
noise gain is set so that speech mean volume minus noise mean volume equals the
target. Without `--noise` the noise is generated pink noise.

Started from the author's own earlier script (scratch-pad/build-with-gemini/tools/mix_snr.py),
extended with argument validation and a `--noise` option.
"""

import argparse
import re
import subprocess
import sys
from pathlib import Path


def mean_db(source: str, *, is_filter: bool = False) -> float:
    """Mean volume in dB of a file or of an ffmpeg lavfi source."""
    cmd = ["ffmpeg", "-hide_banner", "-nostats"]
    cmd += ["-f", "lavfi", "-i", source] if is_filter else ["-i", source]
    cmd += ["-af", "volumedetect", "-f", "null", "-"]
    stderr = subprocess.run(cmd, capture_output=True, text=True, check=False).stderr
    match = re.search(r"mean_volume: (-?[\d.]+) dB", stderr)
    if not match:
        raise ValueError(f"could not measure mean volume of {source}")
    return float(match.group(1))


def duration(path: str) -> float:
    out = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "csv=p=0",
            path,
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return float(out.strip())


def mix(
    speech: str, out: str, snr_db: float, noise: str | None = None
) -> tuple[float, float, float]:
    """Write speech + noise to `out`; return (speech dB, noise dB, noise gain dB)."""
    seconds = duration(speech)
    speech_db = mean_db(speech)

    if noise is None:
        pink = f"anoisesrc=color=pink:sample_rate=16000:amplitude=0.3:duration={seconds:.2f}"
        noise_db = mean_db(pink, is_filter=True)
        noise_input = ["-f", "lavfi", "-i", pink]
    else:
        noise_db = mean_db(noise)
        # Loop a short noise file so it covers the whole speech clip.
        noise_input = ["-stream_loop", "-1", "-i", noise]

    gain = speech_db - snr_db - noise_db
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            speech,
            *noise_input,
            "-filter_complex",
            f"[1:a]volume={gain:.2f}dB[n];[0:a][n]amix=inputs=2:duration=first:normalize=0[o]",
            "-map",
            "[o]",
            "-ar",
            "16000",
            "-ac",
            "1",
            "-c:a",
            "pcm_s16le",
            out,
        ],
        check=True,
    )
    return speech_db, noise_db, gain


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m tools.mix_snr",
        description="Mix speech with noise at a target SNR in dB.",
    )
    parser.add_argument("speech", help="input speech WAV")
    parser.add_argument("out", help="output WAV (16 kHz mono 16-bit)")
    parser.add_argument("snr_db", type=float, help="target SNR in dB")
    parser.add_argument(
        "--noise", help="noise WAV to use instead of generated pink noise"
    )
    args = parser.parse_args(
        argv
    )  # exits with status 2 and a usage line on bad arguments

    for label, path in (("speech", args.speech), ("noise", args.noise)):
        if path is not None and not Path(path).is_file():
            parser.error(f"{label} file not found: {path}")

    speech_db, noise_db, gain = mix(
        args.speech, args.out, args.snr_db, noise=args.noise
    )
    print(
        f"speech {speech_db:.1f} dB, noise {noise_db:.1f} dB, gain {gain:+.1f} dB -> {args.out}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
