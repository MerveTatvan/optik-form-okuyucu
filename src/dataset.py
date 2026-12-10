"""Gerçek fotoğraf veri seti: dosya adları, etiketler ve doğru cevaplar.

Fotoğraflar yalnızca okunur; hiçbir dosya taşınmaz, değiştirilmez.
Form ve koşul klasör adından değil dosya adından çıkarılır:
<kod>_<koşul>.jpeg  (kod 20A..20H, 30A..30F)
"""
import csv
import json
import re
from collections import namedtuple
from pathlib import Path

import numpy as np

import omr

PROJECT_DIR = Path(__file__).resolve().parent.parent
PHOTO_DIR = PROJECT_DIR / "data" / "input" / "photos"

CONDITIONS = ("lamba_duz", "gun_duz", "egik", "golge")
NAME_PATTERN = re.compile(
    r"^(?P<form>20|30)(?P<letter>[A-Z])_(?P<condition>"
    + "|".join(CONDITIONS) + r")$"
)
LABEL_VALUE = re.compile(r"^([A-E]|-|[A-E]\+[A-E])$")

Photo = namedtuple("Photo", "path code form condition")


def parse_name(path):
    """Dosya adından (kod, form, koşul) çıkarır; uymuyorsa None döner."""
    match = NAME_PATTERN.match(Path(path).stem)

    if not match:
        return None

    code = match["form"] + match["letter"]
    return code, int(match["form"]), match["condition"]


def list_photos(photo_dir=PHOTO_DIR):
    """Tüm fotoğrafları (.jpg/.jpeg/.JPG ...) kod ve koşula göre sıralı verir."""
    photos = []

    for path in Path(photo_dir).rglob("*"):
        if path.suffix.lower() not in (".jpg", ".jpeg"):
            continue

        parsed = parse_name(path)

        if parsed:
            photos.append(Photo(path, *parsed))

    return sorted(photos, key=lambda p: (p.code, CONDITIONS.index(p.condition)))


def load_labels(photo_dir=PHOTO_DIR):
    """labels_20.csv ve labels_30.csv: kod -> soru başına etiket listesi."""
    labels = {}

    for count in (20, 30):
        path = Path(photo_dir) / f"labels_{count}.csv"

        if not path.exists():
            continue

        with open(path, encoding="utf-8", newline="") as file:
            for row in csv.DictReader(file):
                labels[row["form"]] = [
                    row[f"S{number}"] for number in range(1, count + 1)
                ]

    return labels


def label_problems(photo_dir=PHOTO_DIR):
    """Etiket dosyalarındaki tutarsızlıkları listeler (düzeltmez)."""
    problems = []
    labels = load_labels(photo_dir)

    for code, values in labels.items():
        for number, value in enumerate(values, start=1):
            if not LABEL_VALUE.match(value):
                problems.append(f"{code} S{number}: geçersiz değer {value!r}")

    codes = {photo.code for photo in list_photos(photo_dir)}

    for code in sorted(codes - set(labels)):
        problems.append(f"{code}: fotoğraf var, etiket yok")

    for code in sorted(set(labels) - codes):
        problems.append(f"{code}: etiket var, fotoğraf yok")

    return problems


def label_matrix(values):
    """Etiket listesinden (soru, şık) boolean dizisi: işaretli = True."""
    matrix = np.zeros((len(values), 5), bool)

    for number, value in enumerate(values):
        if value != "-":
            for letter in value.split("+"):
                matrix[number, omr.LETTERS.index(letter)] = True

    return matrix


def label_answer(value):
    """Etiketi okuma çıktısıyla aynı biçime çevirir (None, "A", "Çoklu: A, E")."""
    if value == "-":
        return None

    if "+" in value:
        return "Çoklu: " + ", ".join(value.split("+"))

    return value


def load_answer_key(form):
    """Doğru cevap anahtarı: 20 soru için kökteki answer_key.json,
    30 soru için data/input/omr_answer_key_30q.json."""
    path = (
        PROJECT_DIR / "answer_key.json" if form == 20
        else PROJECT_DIR / "data" / "input" / "omr_answer_key_30q.json"
    )

    with open(path, encoding="utf-8") as file:
        return json.load(file)
