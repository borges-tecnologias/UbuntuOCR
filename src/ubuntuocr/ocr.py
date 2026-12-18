"""Reconhecimento de texto com o Tesseract (linha de comando)."""

import re
import shutil
import subprocess
import tempfile

from PIL import Image, ImageOps


class OCRError(Exception):
    pass


def available_languages():
    if not shutil.which("tesseract"):
        return []
    try:
        out = subprocess.run(["tesseract", "--list-langs"], capture_output=True,
                             text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    langs = [l.strip() for l in out.splitlines()[1:] if l.strip()]
    return [l for l in langs if l != "osd"]


def preprocess(img, upscale=True):
    img = img.convert("L")
    if upscale:
        # O Tesseract trabalha melhor com letras de ~30px de altura.
        w, h = img.size
        factor = 1
        if h < 400 or w < 800:
            factor = 3 if max(w, h) < 300 else 2
        if factor > 1:
            img = img.resize((w * factor, h * factor), Image.LANCZOS)
    # Texto claro sobre fundo escuro -> inverte (Tesseract prefere texto escuro).
    hist = img.histogram()
    dark = sum(hist[:128])
    if dark > sum(hist[128:]):
        img = ImageOps.invert(img)
    img = ImageOps.autocontrast(img, cutoff=1)
    # Margem branca ajuda na detecção de linhas nas bordas.
    return ImageOps.expand(img, border=20, fill=255)


def recognize(img, languages, psm=3, upscale=True, keep_line_breaks=True):
    if not shutil.which("tesseract"):
        raise OCRError("Tesseract não está instalado (sudo apt install tesseract-ocr).")
    avail = set(available_languages())
    langs = [l for l in languages if l in avail] or (["eng"] if "eng" in avail else sorted(avail)[:1])
    if not langs:
        raise OCRError("Nenhum idioma do Tesseract instalado.")

    with tempfile.NamedTemporaryFile(suffix=".png") as tmp:
        preprocess(img, upscale).save(tmp.name)
        cmd = ["tesseract", tmp.name, "stdout", "-l", "+".join(langs), "--psm", str(psm)]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        except subprocess.TimeoutExpired:
            raise OCRError("O reconhecimento demorou demais.")
    if proc.returncode != 0:
        raise OCRError(proc.stderr.strip() or "Falha no Tesseract.")
    return clean_text(proc.stdout, keep_line_breaks)


def clean_text(text, keep_line_breaks=True):
    text = text.replace("\x0c", "")
    lines = [re.sub(r"[ \t]+$", "", l) for l in text.splitlines()]
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if not keep_line_breaks:
        paragraphs = [re.sub(r"-\n(?=\w)", "", p) for p in text.split("\n\n")]
        paragraphs = [re.sub(r"\s*\n\s*", " ", p) for p in paragraphs]
        text = "\n\n".join(re.sub(r" {2,}", " ", p) for p in paragraphs)
    return text
