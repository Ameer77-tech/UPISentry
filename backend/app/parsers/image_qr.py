"""Robust multi-pass QR code decoding for real UPI screenshots (normal, dark-mode inverted, logo, full-screen)."""

from __future__ import annotations

import io
from functools import lru_cache
from typing import Tuple

import cv2
import numpy as np
from PIL import Image, ImageOps


@lru_cache(maxsize=1)
def _get_wechat_detector():
    if hasattr(cv2, "wechat_qrcode_WeChatQRCode"):
        try:
            return cv2.wechat_qrcode_WeChatQRCode()
        except Exception:
            return None
    return None


@lru_cache(maxsize=1)
def _get_aruco_detector():
    if hasattr(cv2, "QRCodeDetectorAruco"):
        try:
            return cv2.QRCodeDetectorAruco()
        except Exception:
            return None
    return None


def _try_standard_cv2(detector: cv2.QRCodeDetector, img: np.ndarray) -> str | None:
    try:
        data, _, _ = detector.detectAndDecode(img)
        if data and data.strip():
            return data.strip()
        ok, decoded_list, _, _ = detector.detectAndDecodeMulti(img)
        if ok and decoded_list:
            for item in decoded_list:
                if item and item.strip():
                    return item.strip()
    except cv2.error:
        return None
    return None


def _try_wechat(img: np.ndarray) -> str | None:
    wc = _get_wechat_detector()
    if wc is None:
        return None
    try:
        res, _ = wc.detectAndDecode(img)
        for item in res or ():
            if item and item.strip():
                return item.strip()
    except Exception:
        return None
    return None


def _try_aruco(img: np.ndarray) -> str | None:
    aruco = _get_aruco_detector()
    if aruco is None:
        return None
    try:
        data, _, _ = aruco.detectAndDecode(img)
        if data and data.strip():
            return data.strip()
    except Exception:
        return None
    return None


def _decode_variants(detector: cv2.QRCodeDetector, bgr: np.ndarray, gray: np.ndarray) -> Tuple[str | None, str]:
    inv_gray = cv2.bitwise_not(gray)
    inv_bgr = cv2.bitwise_not(bgr)

    # 1. Direct standard passes (light-mode & dark-mode inverted)
    for img_variant, label in (
        (bgr, "opencv_direct"),
        (inv_gray, "opencv_inverted"),
    ):
        decoded = _try_standard_cv2(detector, img_variant)
        if decoded:
            return decoded, label

    # 2. WeChat CNN QR detector (handles center logos like PhonePe/Paytm/GPay + curved/noisy screenshots)
    for img_variant, label in (
        (bgr, "wechat_direct"),
        (inv_bgr, "wechat_inverted"),
    ):
        decoded = _try_wechat(img_variant)
        if decoded:
            return decoded, label

    # 3. Otsu binarized + white quiet-zone padding (light-mode & dark-mode inverted)
    for src, label in (
        (gray, "opencv_otsu_padded"),
        (inv_gray, "opencv_inverted_otsu_padded"),
    ):
        _, thresh = cv2.threshold(src, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        padded = cv2.copyMakeBorder(thresh, 40, 40, 40, 40, cv2.BORDER_CONSTANT, value=255)
        decoded = _try_standard_cv2(detector, padded) or _try_aruco(padded)
        if decoded:
            return decoded, label

    # 4. Multi-scale passes (downscale giant phone screenshots, upscale tiny/low-res crops)
    height, width = gray.shape[:2]
    scales: list[float] = []
    if max(height, width) > 1200:
        scales.append(800.0 / max(height, width))
    if max(height, width) < 900:
        scales.append(2.0)

    for scale in scales:
        interp = cv2.INTER_AREA if scale < 1.0 else cv2.INTER_CUBIC
        for src, label in (
            (gray, f"opencv_scaled_{scale:.2f}"),
            (inv_gray, f"opencv_inverted_scaled_{scale:.2f}"),
        ):
            resized = cv2.resize(src, None, fx=scale, fy=scale, interpolation=interp)
            padded = cv2.copyMakeBorder(resized, 32, 32, 32, 32, cv2.BORDER_CONSTANT, value=255)
            decoded = _try_standard_cv2(detector, padded) or _try_wechat(
                cv2.cvtColor(padded, cv2.COLOR_GRAY2BGR)
            )
            if decoded:
                return decoded, label

    return None, "not_found"


def decode_qr_from_bytes(image_bytes: bytes) -> Tuple[str | None, str]:
    """Decode a QR payload from raw image bytes with light/dark/logo/crop fallbacks."""
    if not image_bytes:
        return None, "none"

    try:
        pil_img = Image.open(io.BytesIO(image_bytes))
        pil_img = ImageOps.exif_transpose(pil_img).convert("RGB")
    except Exception:
        return None, "invalid_image"

    rgb = np.array(pil_img)
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    detector = cv2.QRCodeDetector()

    decoded, method = _decode_variants(detector, bgr, gray)
    if decoded:
        return decoded, method

    # 5. Tall phone screenshot crops (top-center / center square where payment apps place QR)
    h, w = gray.shape[:2]
    if h > w * 1.25:
        regions = (
            ("center_crop", int(h * 0.15), int(h * 0.80)),
            ("upper_crop", 0, int(h * 0.65)),
            ("lower_crop", int(h * 0.30), h),
        )
        for region_name, y0, y1 in regions:
            crop_bgr = bgr[y0:y1, :]
            crop_gray = gray[y0:y1, :]
            decoded, sub_method = _decode_variants(detector, crop_bgr, crop_gray)
            if decoded:
                return decoded, f"{region_name}_{sub_method}"

    return None, "not_found"
