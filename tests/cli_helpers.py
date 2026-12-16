import os
import subprocess
import sys

KEY = "00112233445566778899aabbccddeeff"
OTHER_KEY = "ffeeddccbbaa99887766554433221100"
AAD = "aabbccddeeff"

ALL_MODES = ("ecb", "cbc", "cfb", "ofb", "ctr", "gcm", "etm")


def _env():
    return {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}


def run_cryptocore(*arguments, stdin_data=None):
    return subprocess.run(
        [sys.executable, "-m", "cryptocore.cli_parser", *arguments],
        input=stdin_data,
        capture_output=True,
        env=_env(),
    )


def text(data: bytes) -> str:
    return data.decode("utf-8", errors="replace").replace("\r\n", "\n")


def encrypt_file(mode, src, dst, key=KEY, aad=None, extra=()):
    args = ["--algorithm", "aes", "--mode", mode, "--encrypt", "--key", key,
            "--input", str(src), "--output", str(dst)]
    if aad is not None:
        args += ["--aad", aad]
    return run_cryptocore(*args, *extra)


def decrypt_file(mode, src, dst, key=KEY, aad=None, extra=()):
    args = ["--algorithm", "aes", "--mode", mode, "--decrypt", "--key", key,
            "--input", str(src), "--output", str(dst)]
    if aad is not None:
        args += ["--aad", aad]
    return run_cryptocore(*args, *extra)
