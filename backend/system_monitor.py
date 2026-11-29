"""
WS Control Center — System Monitor
Reads real metrics straight from /proc and /sys (no external deps).
Maintains a background sampler thread so CPU% and network rates are accurate.
"""
from __future__ import annotations

import os
import time
import threading
import shutil
from pathlib import Path
from typing import Dict, List, Optional


class SystemMonitor:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._prev_cpu: Optional[tuple] = None
        self._prev_net: Optional[tuple] = None
        self._cpu_percent: float = 0.0
        self._net_rx_rate: float = 0.0
        self._net_tx_rate: float = 0.0
        self._per_core: List[float] = []
        self._last_ts: float = time.time()
        self._history: List[Dict] = []
        self._running = False
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._running = False

    def _loop(self) -> None:
        while self._running:
            try:
                self.sample()
            except Exception:
                pass
            time.sleep(1.0)

    def _read_cpu_times(self) -> Optional[tuple]:
        try:
            with open("/proc/stat") as f:
                line = f.readline()
            parts = [int(x) for x in line.split()[1:]]
            idle = parts[3] + (parts[4] if len(parts) > 4 else 0)
            total = sum(parts[:8])
            return idle, total
        except Exception:
            return None

    def _read_per_core(self) -> List[float]:
        cores: List[float] = []
        try:
            with open("/proc/stat") as f:
                lines = f.readlines()
            for line in lines:
                if not line.startswith("cpu") or line.startswith("cpu "):
                    continue
                parts = [int(x) for x in line.split()[1:]]
                idle = parts[3] + (parts[4] if len(parts) > 4 else 0)
                total = sum(parts[:8])
                if total == 0:
                    cores.append(0.0)
                    continue
                cores.append(round(100.0 * (1 - idle / total), 1))
        except Exception:
            pass
        return cores

    def _read_net(self) -> Optional[tuple]:
        try:
            rx = tx = 0
            with open("/proc/net/dev") as f:
                for line in f.readlines()[2:]:
                    if ":" not in line:
                        continue
                    iface, data = line.split(":", 1)
                    if iface.strip() == "lo":
                        continue
                    fields = data.split()
                    rx += int(fields[0])
                    tx += int(fields[8])
            return rx, tx
        except Exception:
            return None

    def sample(self) -> None:
        now = time.time()
        with self._lock:
            cur = self._read_cpu_times()
            if cur and self._prev_cpu:
                idle_d = cur[0] - self._prev_cpu[0]
                total_d = cur[1] - self._prev_cpu[1]
                if total_d > 0:
                    self._cpu_percent = round(100.0 * (1 - idle_d / total_d), 1)
            if cur:
                self._prev_cpu = cur
            self._per_core = self._read_per_core()

            net = self._read_net()
            if net and self._prev_net:
                dt = max(now - self._last_ts, 0.001)
                self._net_rx_rate = round((net[0] - self._prev_net[0]) / dt, 1)
                self._net_tx_rate = round((net[1] - self._prev_net[1]) / dt, 1)
            if net:
                self._prev_net = net
            self._last_ts = now

            mem = self.memory()
            self._history.append({
                "t": now,
                "cpu": self._cpu_percent,
                "mem": mem.get("percent", 0),
            })
            if len(self._history) > 60:
                self._history = self._history[-60:]

    def cpu(self) -> Dict:
        with self._lock:
            try:
                load = os.getloadavg()
            except Exception:
                load = (0, 0, 0)
            return {
                "percent": self._cpu_percent,
                "per_core": self._per_core,
                "cores": len(self._per_core) or (os.cpu_count() or 1),
                "load": [round(x, 2) for x in load],
            }

    def memory(self) -> Dict:
        info: Dict[str, int] = {}
        try:
            with open("/proc/meminfo") as f:
                for line in f:
                    k, v = line.split(":", 1)
                    info[k.strip()] = int(v.strip().split()[0]) * 1024
        except Exception:
            return {"total": 0, "used": 0, "available": 0, "percent": 0}
        total = info.get("MemTotal", 0)
        available = info.get("MemAvailable", info.get("MemFree", 0))
        used = total - available
        pct = round(100 * used / total, 1) if total else 0
        return {
            "total": total,
            "used": used,
            "available": available,
            "percent": pct,
            "swap_total": info.get("SwapTotal", 0),
            "swap_used": info.get("SwapTotal", 0) - info.get("SwapFree", 0),
        }

    def disk(self) -> List[Dict]:
        mounts = []
        seen = set()
        try:
            with open("/proc/mounts") as f:
                for line in f:
                    parts = line.split()
                    if len(parts) < 3:
                        continue
                    dev, mnt, fstype = parts[0], parts[1], parts[2]
                    if not (dev.startswith("/dev/") or fstype in ("zfs", "btrfs")):
                        continue
                    if fstype in ("proc", "sysfs", "tmpfs", "devtmpfs", "cgroup", "cgroup2", "squashfs"):
                        continue
                    if mnt in seen:
                        continue
                    seen.add(mnt)
                    try:
                        usage = shutil.disk_usage(mnt)
                    except Exception:
                        continue
                    if usage.total == 0:
                        continue
                    mounts.append({
                        "mount": mnt, "device": dev, "fstype": fstype,
                        "total": usage.total, "used": usage.used, "free": usage.free,
                        "percent": round(100 * usage.used / usage.total, 1),
                    })
        except Exception:
            pass
        if not any(m["mount"] == "/" for m in mounts):
            try:
                u = shutil.disk_usage("/")
                mounts.insert(0, {
                    "mount": "/", "device": "root", "fstype": "unknown",
                    "total": u.total, "used": u.used, "free": u.free,
                    "percent": round(100 * u.used / u.total, 1),
                })
            except Exception:
                pass
        return mounts[:6]

    def temperatures(self) -> List[Dict]:
        temps = []
        base = Path("/sys/class/hwmon")
        if base.exists():
            for hw in base.iterdir():
                try:
                    name = (hw / "name").read_text().strip()
                except Exception:
                    name = hw.name
                for tf in hw.glob("temp*_input"):
                    try:
                        raw = int(tf.read_text().strip())
                        lbl_path = hw / tf.name.replace("_input", "_label")
                        lbl = lbl_path.read_text().strip() if lbl_path.exists() else name
                        temps.append({"label": lbl, "celsius": round(raw / 1000, 1)})
                    except Exception:
                        continue
        if not temps:
            tz = Path("/sys/class/thermal")
            if tz.exists():
                for z in tz.glob("thermal_zone*"):
                    try:
                        raw = int((z / "temp").read_text().strip())
                        typ = (z / "type").read_text().strip()
                        temps.append({"label": typ, "celsius": round(raw / 1000, 1)})
                    except Exception:
                        continue
        return temps[:8]

    def uptime(self) -> float:
        try:
            with open("/proc/uptime") as f:
                return float(f.read().split()[0])
        except Exception:
            return 0.0

    def network(self) -> Dict:
        with self._lock:
            return {"rx_rate": self._net_rx_rate, "tx_rate": self._net_tx_rate}

    def processes(self, limit: int = 12) -> List[Dict]:
        procs = []
        try:
            clk = os.sysconf("SC_CLK_TCK")
            page = os.sysconf("SC_PAGE_SIZE")
            total_mem = self.memory().get("total", 1) or 1
            for pid_dir in Path("/proc").iterdir():
                if not pid_dir.name.isdigit():
                    continue
                try:
                    stat = (pid_dir / "stat").read_text()
                    lparen = stat.find("(")
                    rparen = stat.rfind(")")
                    comm = stat[lparen + 1:rparen]
                    rest = stat[rparen + 2:].split()
                    utime = int(rest[11]); stime = int(rest[12])
                    rss = int(rest[21]) * page
                    cpu_ticks = utime + stime
                    procs.append({
                        "pid": int(pid_dir.name), "name": comm, "state": rest[0],
                        "cpu": round(100 * cpu_ticks / max(1.0, clk * max(1.0, self.uptime())), 2),
                        "mem": round(100 * rss / total_mem, 1), "rss": rss,
                    })
                except Exception:
                    continue
        except Exception:
            pass
        procs.sort(key=lambda p: p["cpu"], reverse=True)
        return procs[:limit]

    def info(self) -> Dict:
        def read(path, default=""):
            try:
                return Path(path).read_text().strip()
            except Exception:
                return default
        cpu_model = "Unknown CPU"
        try:
            with open("/proc/cpuinfo") as f:
                for line in f:
                    if line.startswith("model name"):
                        cpu_model = line.split(":", 1)[1].strip()
                        break
        except Exception:
            pass
        distro = "Linux"
        try:
            with open("/etc/os-release") as f:
                for line in f:
                    if line.startswith("PRETTY_NAME="):
                        distro = line.split("=", 1)[1].strip().strip('"')
                        break
        except Exception:
            pass
        return {
            "hostname": read("/proc/sys/kernel/hostname", "localhost"),
            "kernel": read("/proc/sys/kernel/osrelease", ""),
            "distro": distro,
            "cpu_model": cpu_model,
            "cores": os.cpu_count() or 1,
            "uptime": self.uptime(),
        }

    def history(self) -> List[Dict]:
        with self._lock:
            return list(self._history)

    def snapshot(self) -> Dict:
        return {
            "cpu": self.cpu(),
            "memory": self.memory(),
            "disk": self.disk(),
            "temperatures": self.temperatures(),
            "network": self.network(),
            "uptime": self.uptime(),
            "info": self.info(),
            "history": self.history(),
        }


monitor = SystemMonitor()
