"""Uçtan uca akış: görüntü -> doğrulama -> hizalama -> okuma -> puanlama -> görselleştirme."""
from pathlib import Path
from typing import Optional, Union

import numpy as np

from . import io
from .align import AlignmentError, AlignResult, align_form
from .grader import AnswerKey, GradeResult, grade
from .reader import ReadResult, ReaderParams, read_form
from .validator import ValidationResult, validate_form
from .visualize import draw_markers, draw_overlay


class NotAFormError(AlignmentError):
    """Yüklenen görüntü bu sistemin optik formu değil (validator.py kararı)."""

    def __init__(self, validation: ValidationResult):
        super().__init__(validation.message)
        self.validation = validation


def process_image(
    source: Union[str, Path, np.ndarray],
    key: AnswerKey,
    params: Optional[ReaderParams] = None,
    debug_dir: Optional[Path] = None,
    validate: bool = True,
    detector=None,
) -> tuple[GradeResult, ReadResult, AlignResult, np.ndarray]:
    """Döndürür: (puan sonucu, okuma sonucu, hizalama sonucu, renkli sonuç görseli).

    validate=True iken görüntü önce validator.validate_form ile denetlenir; form değilse
    NotAFormError (AlignmentError alt sınıfı) fırlatılır.
    """
    img = io.imread(source) if not isinstance(source, np.ndarray) else source
    if validate:
        v = validate_form(img, detector)
        if not v.is_form:
            raise NotAFormError(v)
        aligned = v.aligned
    else:
        aligned = align_form(img)
    read = read_form(aligned.warped, params)
    result = grade(read, key)
    overlay = draw_overlay(aligned.warped, read, key, result)

    if debug_dir is not None:
        debug_dir = Path(debug_dir)
        io.imwrite(debug_dir / "1_isaretciler_maske.png", aligned.marker_mask)
        io.imwrite(debug_dir / "2_bulunan_koseler.png", draw_markers(aligned.image, aligned.markers))
        io.imwrite(debug_dir / "3_hizalanmis_form.png", aligned.warped)
        io.imwrite(debug_dir / "4_isik_duzeltilmis.png", read.normalized)
    return result, read, aligned, overlay
