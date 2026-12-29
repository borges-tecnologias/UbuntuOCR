"""Verificação e instalação de atualizações a partir das Releases do GitHub."""

import hashlib
import json
import re
import subprocess
import tempfile
import urllib.request
from pathlib import Path

from . import BUILD, __version__

REPO = "borges-tecnologias/UbuntuOCR"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
ASSET_SUFFIX = "-linux-amd64.deb"
INSTALLED_TAG = f"v{__version__}-{BUILD}"


def parse(tag):
    """'v1.4.0-build.07' -> (1, 4, 0, 7); 'v1.4.0' -> (1, 4, 0, 0)."""
    m = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)(?:-build\.?(\d+))?", tag.strip())
    if not m:
        return None
    return tuple(int(g or 0) for g in m.groups())


def label(tag):
    """'v1.4.0-build.07' -> '1.4.0 (build.07)'."""
    v = parse(tag)
    if not v:
        return tag
    return f"{v[0]}.{v[1]}.{v[2]}" + (f" (build.{v[3]:02d})" if v[3] else "")


def published_version():
    """Lê a última Release: {'tag', 'url', 'sha256', 'name'}; url/sha256 None sem instalador."""
    req = urllib.request.Request(API, headers={"Accept": "application/vnd.github+json",
                                               "User-Agent": "UbuntuOCR-updater"})
    with urllib.request.urlopen(req, timeout=15) as r:
        data = json.load(r)
    info = {"tag": data["tag_name"], "url": None, "sha256": None, "name": None}
    for asset in data.get("assets", []):
        digest = asset.get("digest") or ""
        url = asset.get("browser_download_url", "")
        if (asset.get("name", "").endswith(ASSET_SUFFIX) and digest.startswith("sha256:")
                and url.startswith(f"https://github.com/{REPO}/releases/download/")):
            info.update(url=url, sha256=digest.split(":", 1)[1].lower(), name=asset["name"])
            break
    return info


def is_newer(tag):
    remote, local = parse(tag), parse(INSTALLED_TAG)
    return bool(remote and local and remote > local)


def message(tag):
    local, remote = label(INSTALLED_TAG), label(tag)
    if parse(tag) == parse(INSTALLED_TAG):
        return f"Você está na versão {local}, a mesma versão que está no GitHub."
    return f"Você está na versão {local} e no GitHub está a versão {remote}."


def download_and_install(info):
    """Baixa o .deb, confere o SHA-256 do GitHub e instala com pkexec. Levanta RuntimeError."""
    if not info.get("url") or not info.get("sha256"):
        raise RuntimeError("A Release não tem um instalador .deb com SHA-256.")
    path = Path(tempfile.mkdtemp(prefix="ubuntuocr-update-")) / info["name"]
    req = urllib.request.Request(info["url"], headers={"User-Agent": "UbuntuOCR-updater"})
    h = hashlib.sha256()
    with urllib.request.urlopen(req, timeout=60) as r, open(path, "wb") as f:
        for chunk in iter(lambda: r.read(65536), b""):
            h.update(chunk)
            f.write(chunk)
    if h.hexdigest() != info["sha256"]:
        path.unlink(missing_ok=True)
        raise RuntimeError("O arquivo baixado não confere com o SHA-256 do GitHub. Nada foi instalado.")
    path.parent.chmod(0o755)  # o apt (root/_apt) precisa ler o arquivo
    path.chmod(0o644)
    proc = subprocess.run(["pkexec", "apt-get", "install", "-y", str(path)],
                          capture_output=True, text=True)
    if proc.returncode == 126:
        raise RuntimeError("Instalação cancelada: a senha de administrador não foi confirmada.")
    if proc.returncode != 0:
        raise RuntimeError((proc.stderr.strip() or proc.stdout.strip()).splitlines()[-1]
                           if (proc.stderr or proc.stdout).strip() else "Falha ao instalar o pacote.")


if __name__ == "__main__":  # autoteste: python3 -m ubuntuocr.update
    assert parse("v1.4.0-build.07") == (1, 4, 0, 7) and parse("v1.4.0") == (1, 4, 0, 0)
    assert parse("v1.4.0-build.08") > parse("v1.4.0-build.07") > parse("v1.4.0")
    assert parse("lixo") is None and label("v1.4.0-build.07") == "1.4.0 (build.07)"
    assert "a mesma versão" in message(INSTALLED_TAG)
    print("ok")
