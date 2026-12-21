"""Optional opt-in camera face-presence check; not biometric identity verification."""
from core.camera_verification import detect_face_presence

def camera_check(parameters: dict, player=None) -> str:
    p = parameters or {}
    result = detect_face_presence(consent=bool(p.get("consent", False)), camera_index=int(p.get("camera_index", 0)))
    if not result.get("ok"):
        return result.get("reason", "Camera check failed.")
    if result.get("face_present"):
        return f"Camera sees {result.get('count', 1)} face(s). This only detects face presence; it does not identify or verify the person."
    return "No face detected in the current frame. This does not mean the camera user is unknown."

TOOL = {"name": "camera_check", "description": "With explicit consent, check whether a face is visible to the webcam. It does not identify a person or infer gender. Use only when the user asks for a camera check.", "parameters": {"type": "OBJECT", "properties": {"consent": {"type": "BOOLEAN", "description": "Must be true after the user explicitly permits camera access"}, "camera_index": {"type": "INTEGER", "description": "Camera device index, default 0"}}, "required": ["consent"]}, "handler": camera_check}
