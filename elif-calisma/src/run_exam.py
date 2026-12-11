
import argparse
import cv2
import json
import sys
from pathlib import Path

import bubbles
import omr

PROJECT_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = PROJECT_DIR / "data" / "output"

# --form verilmediğinde: 30 soruluk form, perspektif düzeltme yok
DEFAULT_FORM = 30


def parse_args(argv):
    parser = argparse.ArgumentParser(
        description=(
            "Optik formu okuyup puanlar. --form verilirse okumadan önce "
            "perspektif düzeltilir. Argümansız çalıştırınca 30 soruluk "
            "form düzeltme yapılmadan okunur. Gerçek telefon fotoğrafları "
            "için --form ile birlikte --method gri kullanın."
        )
    )
    parser.add_argument(
        "--form", type=int, choices=sorted(omr.LAYOUTS),
        help="Formdaki soru sayısı"
    )
    parser.add_argument(
        "--image", type=Path,
        help="Öğrenci formu (verilmezse seçme penceresi açılır)"
    )
    parser.add_argument(
        "--key", type=Path,
        help="Cevap anahtarı JSON (verilmezse seçme penceresi açılır)"
    )
    parser.add_argument(
        "--output-dir", type=Path,
        help="Sonuç klasörü (varsayılan: data/output)"
    )
    parser.add_argument(
        "--method", choices=("sabit", "gri"), default="sabit",
        help=(
            "Okuma yöntemi. sabit (varsayılan): sabit eşikli okuma, temiz "
            "(bilgisayarda üretilmiş) formlar için. gri: köşe bulma, ızgara "
            "hizalama ve gri skor; gerçek fotoğraflar için (--form gerekli)"
        )
    )
    args = parser.parse_args(argv)

    if args.method == "gri" and args.form is None:
        parser.error("--method gri için --form gerekli.")

    if args.form is None and (args.image or args.key or args.output_dir):
        parser.error("--image, --key ve --output-dir için --form gerekli.")

    return args


def choose_file(title, filetypes):
    """Kullanıcının bilgisayarından dosya seçmesini sağlar."""
    # tkinter yalnızca pencere gerektiğinde yüklenir; böylece ekransız
    # sunucuda/Docker'da (web arayüzü, testler) modül sorunsuz içe aktarılır.
    from tkinter import filedialog

    return filedialog.askopenfilename(
        title=title,
        filetypes=filetypes
    )


def select_files(image_path, key_path):
    """Eksik dosya yollarını pencereyle sorar. İptal edilirse None döner."""
    if image_path and key_path:
        return image_path, key_path

    import tkinter as tk

    root = tk.Tk()
    root.withdraw()

    print("\n=== OPTİK FORM OKUMA SİSTEMİ ===")
    print("Önce sınav görselini, sonra cevap anahtarını seç.")

    if not image_path:
        image_path = choose_file(
            "Öğrenci optik formunu seç",
            [
                ("Görüntü dosyaları", "*.png *.jpg *.jpeg *.bmp"),
                ("Tüm dosyalar", "*.*")
            ]
        )

    if not image_path:
        print("Sınav görseli seçilmedi. İşlem iptal edildi.")
        root.destroy()
        return None

    if not key_path:
        key_path = choose_file(
            "Cevap anahtarını seç",
            [
                ("JSON dosyaları", "*.json"),
                ("Tüm dosyalar", "*.*")
            ]
        )

    if not key_path:
        print("Cevap anahtarı seçilmedi. İşlem iptal edildi.")
        root.destroy()
        return None

    root.destroy()
    return image_path, key_path


def load_answer_key(key_path):
    """Cevap anahtarını okuyup doğrular; (anahtar, soru numaraları) döner."""
    try:
        with open(key_path, "r", encoding="utf-8") as file:
            answer_key = json.load(file)
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(
            f"Cevap anahtarı okunamadı: {error}"
        ) from error

    if not isinstance(answer_key, dict) or not answer_key:
        raise ValueError("Cevap anahtarı boş veya geçersiz.")

    # Soru numaralarını ve cevapları kontrol et
    try:
        question_numbers = sorted(
            int(question) for question in answer_key
        )
    except (ValueError, TypeError) as error:
        raise ValueError(
            "Cevap anahtarındaki soru numaraları sayısal olmalı."
        ) from error

    expected_numbers = list(range(1, len(question_numbers) + 1))

    if question_numbers != expected_numbers:
        raise ValueError(
            "Soru numaraları 1'den başlayarak sıralı olmalı."
        )

    answer_key = {
        str(int(question)): str(answer).strip().upper()
        for question, answer in answer_key.items()
    }

    for question, answer in answer_key.items():
        if answer not in omr.LETTERS:
            raise ValueError(
                f"{question}. sorunun cevabı A, B, C, D veya E olmalı."
            )

    return answer_key, question_numbers


def save_image(path, image, error_message):
    if not cv2.imwrite(str(path), image):
        raise OSError(error_message)


def main(argv=()):
    args = parse_args(list(argv))

    # --form verildiyse düzeltme + okuma + puanlama tek akışta çalışır
    rectify = args.form is not None
    form = args.form or DEFAULT_FORM
    output_dir = args.output_dir or OUTPUT_DIR

    paths = select_files(args.image, args.key)

    if paths is None:
        return

    image_path, key_path = paths
    answer_key, question_numbers = load_answer_key(key_path)

    omr.check_key_length(form, len(question_numbers))

    # Sınav görselini yükle
    image = cv2.imread(str(image_path))

    if image is None:
        raise ValueError("Seçilen sınav görseli okunamadı.")

    result_x = omr.LAYOUTS[form]["result_x"]
    rectified_path = None
    detected_answers = None

    if rectify:
        if args.method == "gri":
            photo = bubbles.read_photo(image, form)
            # bubbles.read_photo form şekli korumasını çağırmaz
            omr.check_form_shape(photo.corners.points, form)
            image, detected_answers = photo.rectified, photo.answers
        else:
            image = omr.rectify(image, form)

        output_dir.mkdir(parents=True, exist_ok=True)
        rectified_path = output_dir / "rectified_form.png"
        save_image(
            rectified_path, image,
            "Düzeltilmiş görüntü kaydedilemedi."
        )

    if detected_answers is None:
        detected_answers = omr.read_marks(image, form, question_numbers)

    annotated = omr.annotate(image, form, detected_answers, result_x)
    result = omr.grade(detected_answers, answer_key)

    # Sonuç dosyalarını kaydet
    output_dir.mkdir(parents=True, exist_ok=True)

    with open(
        output_dir / "detected_answers.json",
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(
            detected_answers,
            file,
            ensure_ascii=False,
            indent=2
        )

    annotated_path = output_dir / "annotated_results.png"
    save_image(annotated_path, annotated, "Sonuç görseli kaydedilemedi.")

    # Sonuç raporu
    print("\n=== SINAV SONUÇLARI ===")

    if args.method == "gri":
        print(f"Okuma yöntemi: gri (eşik {bubbles.MARK_THRESHOLD})")

    for question, detected in detected_answers.items():
        expected = answer_key[question]
        answer_text = detected if detected is not None else "Boş"

        print(
            f"Soru {question:>2}: "
            f"Öğrenci={answer_text} | Anahtar={expected}"
        )

    print("\n=== PUANLAMA ===")
    print(f"Toplam soru: {len(answer_key)}")
    print(f"Doğru: {result['correct']}")
    print(f"Yanlış: {result['wrong']}")
    print(f"Boş: {result['blank']}")
    print(f"Çoklu işaretleme: {result['multiple']}")
    print(f"Puan: {result['score']:.2f}/100")

    print("\nSonuç dosyaları:")

    if rectified_path:
        print(rectified_path)

    print(output_dir / "detected_answers.json")
    print(annotated_path)


if __name__ == "__main__":
    main(sys.argv[1:])
