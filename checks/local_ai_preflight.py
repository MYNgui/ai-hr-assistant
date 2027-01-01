"""Report local AI prerequisites on the WSL host without installing packages."""
import argparse
import ctypes
from importlib import metadata
from pathlib import Path
import platform
import shutil
import subprocess
import sys


def command(*args, stdin=None):
    try:
        result = subprocess.run(args, input=stdin, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f"Unavailable ({exc})"
    if result.returncode:
        return f"Exit {result.returncode}: {result.stderr.strip() or result.stdout.strip()}"
    return result.stdout.strip()


def cuda_devices():
    try:
        cuda = ctypes.CDLL("libcuda.so.1")
    except OSError:
        cuda = ctypes.CDLL("/usr/lib/wsl/lib/libcuda.so.1")

    def check(fn, *args):
        code = fn(*args)
        if code:
            raise RuntimeError(f"{fn.__name__} returned CUDA error {code}")

    check(cuda.cuInit, 0)
    count = ctypes.c_int()
    version = ctypes.c_int()
    check(cuda.cuDriverGetVersion, ctypes.byref(version))
    check(cuda.cuDeviceGetCount, ctypes.byref(count))
    print(f"Driver CUDA API {version.value // 1000}.{version.value % 1000 // 10}, devices {count.value}")
    for index in range(count.value):
        device = ctypes.c_int()
        name = ctypes.create_string_buffer(128)
        total = ctypes.c_size_t()
        major, minor = ctypes.c_int(), ctypes.c_int()
        check(cuda.cuDeviceGet, ctypes.byref(device), index)
        check(cuda.cuDeviceGetName, name, len(name), device)
        check(cuda.cuDeviceTotalMem_v2, ctypes.byref(total), device)
        check(cuda.cuDeviceComputeCapability, ctypes.byref(major), ctypes.byref(minor), device)
        print(f"GPU {index}: {name.value.decode()}, {total.value // 2**20} MiB, "
              f"compute capability {major.value}.{minor.value}")
    return count.value


def probe():
    try:
        return cuda_devices() > 0
    except (AttributeError, RuntimeError, OSError) as exc:
        print(f"CUDA unavailable: {exc}")
        return False


def docker_probe():
    # Reuse a local Python image by ID. Never copy the app's mounts or environment.
    for name in ("aihr-dev-backend-1", "aihr-sit-backend-1", "aihr-stg-backend-1"):
        image = command("docker", "container", "inspect", "--format", "{{.Image}}", name)
        if image.startswith("sha256:"):
            result = command("docker", "run", "--rm", "--pull", "never", "--network", "none",
                             "--read-only", "--gpus", "all", "--entrypoint", "python",
                             "-i", image, "-IB", "-", "--probe-only",
                             stdin=Path(__file__).read_text(encoding="utf-8"))
            print(result)
            return result.endswith("CUDA DETECTED")
    print("No local non-production backend container found. Docker GPU check skipped.")
    return False


def report():
    print("WSL host", platform.release(), platform.machine(), "Python", platform.python_version())
    print("GPU bridge /dev/dxg:", Path("/dev/dxg").exists())
    print(command("free", "-h"))
    for mount in ("/", "/mnt/c", "/mnt/d"):
        if Path(mount).is_mount():
            print(f"{mount} free: {shutil.disk_usage(mount).free / 2**30:.1f} GiB")
    smi = shutil.which("nvidia-smi") or "/usr/lib/wsl/lib/nvidia-smi"
    print("GPU, driver, total / free VRAM, utilization")
    print(command(smi, "--query-gpu=name,driver_version,memory.total,memory.free,utilization.gpu",
                  "--format=csv,noheader"))
    print("nvcc:", command("nvcc", "--version") if shutil.which("nvcc") else "not on PATH")
    for package in ("torch", "transformers", "peft", "bitsandbytes"):
        try:
            print(package, metadata.version(package))
        except metadata.PackageNotFoundError:
            print(package, "not installed in this interpreter")
    print("Docker:", command("docker", "version", "--format", "{{.Server.Version}}"))
    print(command("docker", "system", "df"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--docker", action="store_true", help="Also probe a disposable GPU container")
    mode.add_argument("--probe-only", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if not args.probe_only:
        report()
    host = probe()
    if host:
        print("CUDA DETECTED")
    container = True
    if args.docker:
        print("Docker GPU probe")
        container = docker_probe()
    return 0 if host and container else 1


if __name__ == "__main__":
    sys.exit(main())
