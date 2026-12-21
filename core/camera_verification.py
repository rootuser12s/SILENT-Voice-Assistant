"""Opt-in camera presence check; deliberately not facial identity verification."""
from __future__ import annotations

def detect_face_presence(*, consent: bool = False, camera_index: int = 0) -> dict:
    if not consent:
        return {"ok": False, "reason": "Camera access requires explicit user consent."}
    try:
        import cv2
    except ImportError:
        return {"ok": False, "reason": "OpenCV is not installed."}
    cap = cv2.VideoCapture(camera_index)
    try:
        if not cap.isOpened():
            return {"ok": False, "reason": "Camera could not be opened."}
        ok, frame = cap.read()
        if not ok:
            return {"ok": False, "reason": "Camera opened but no frame was received."}
        cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        cascade = cv2.CascadeClassifier(cascade_path)
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(60, 60))
        return {"ok": True, "face_present": bool(len(faces)), "count": int(len(faces)),
                "reason": "Face presence detected; this does not verify identity or gender."}
    except Exception as exc:
        return {"ok": False, "reason": f"Camera check failed: {type(exc).__name__}: {exc}"}
    finally:
        cap.release()
