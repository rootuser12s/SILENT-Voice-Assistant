"""
core/offscreen_renderer.py — Live Holographic Scene Compositor for SILENT V2.

Renders the complete SILENT V2 Holographic Command Center canvas (1672x941)
matching the Final Labelled Holographic GUI Reference (`Silent V2 Cyberpunk AI Dashboard.png`):
  - Top-Left: SILENT V2 / ADVANCED AI ASSISTANT triangular shield branding
  - Top-Center: 360° rotating 3D holographic brain, neural pathways, 44 pulsing synaptic nodes & electric arcs
  - Top-Right: Inline Provider & Model selectors (`Provider: Gemini v | Model: gemini-2.5-flash v`), spectrum & window buttons
  - Central Stage: Preserved background eye artwork with water-ripple & holographic scanning waves,
    central female AI avatar with soft cyan/blue facial contour illumination, natural blinking,
    subtle head movement, real audio-synchronized mouth visemes, and platform electric sparks
  - Left Navigation (`Chat`, `Settings`, `Memory`, `Tools`, `About`) & Live Chat Panel with streaming response bubble
  - Right Panels: `SYSTEM STATUS`, `AI FEATURES`, `STUDY MODE (Upload & Learn / Start Study ->)`, `VOICE OPTIONS`, `QUICK ACTIONS`
  - Bottom Panels: `Mic Status`, `REACTOR CORE`, `Listening... Speak now...`, and bottom capability bar
"""

from __future__ import annotations

import math
import time
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from core.avatar_face_engine import EyeRippleEngine, FemaleAvatarController, get_shared_avatar_controller
from core.sys_metrics import GLOBAL_METRICS


def _get_assets_dir() -> Path:
    from core.credential_store import get_app_bundle_dir
    return get_app_bundle_dir() / "assets"


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
            "C:/Windows/Fonts/segoeuib.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
        ]
        if bold
        else [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
            "C:/Windows/Fonts/segoeui.ttf",
            "C:/Windows/Fonts/arial.ttf",
        ]
    )
    for p in candidates:
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size=size)
            except Exception:
                pass
    return ImageFont.load_default()


class HolographicSceneCompositor:
    """Composites the live SILENT V2 Holographic Command Center at 1672x941 matching the Final Reference Image."""

    def __init__(self) -> None:
        assets = _get_assets_dir()
        backdrop_path = assets / "hologram_backdrop.webp"
        if backdrop_path.exists():
            self._backdrop_rgb = np.array(Image.open(backdrop_path).convert("RGB"), dtype=np.uint8)
        else:
            self._backdrop_rgb = np.zeros((941, 1672, 3), dtype=np.uint8)

        # Extract the top-center brain box [68:292, 650:1025] for 3D perspective rotation
        self._by1, self._by2 = 68, 292
        self._bx1, self._bx2 = 650, 1025
        self._brain_crop_rgb = self._backdrop_rgb[self._by1:self._by2, self._bx1:self._bx2].copy()
        bh, bw, _ = self._brain_crop_rgb.shape
        self._b_gx, self._b_gy = np.meshgrid(
            np.arange(bw, dtype=np.float32),
            np.arange(bh, dtype=np.float32),
        )
        bnx = (self._b_gx - bw * 0.5) / (bw * 0.40)
        bny = (self._b_gy - bh * 0.48) / (bh * 0.44)
        br2 = np.clip(bnx * bnx + bny * bny, 0.0, 1.0)
        self._brain_falloff = ((1.0 - br2) ** 1.6).astype(np.float32)

        # Extract the exact left and right eye patches from backdrop so rippling preserves the exact layout
        # without ever touching the Chat panel (x<=512), Avatar hair, or SYSTEM STATUS panel (x>=1188)
        self._eye_left_crop = self._backdrop_rgb[236:524, 518:752].copy()
        self._eye_right_crop = self._backdrop_rgb[236:524, 932:1180].copy()

        thumb_path = assets / "avatar_thumb.png"
        if thumb_path.exists():
            self._thumb_pil = Image.open(thumb_path).convert("RGBA").resize((54, 54), Image.Resampling.LANCZOS)
        else:
            self._thumb_pil = None

        self.eye_engine = EyeRippleEngine(assets / "eyes_hologram.webp")
        self.avatar_engine = get_shared_avatar_controller(assets / "avatar_center.webp")

        rng = np.random.default_rng(108)
        self._brain_nodes = [
            (float(rng.uniform(-125, 125)), float(rng.uniform(-58, 45)), float(rng.uniform(0, math.tau)))
            for _ in range(44)
        ]
        self._platform_particles = [
            (float(rng.uniform(555, 1115)), float(rng.uniform(510, 815)), float(rng.uniform(0.6, 1.8)), float(rng.uniform(0, math.tau)))
            for _ in range(48)
        ]
        self._arc_seeds = [float(rng.uniform(0, math.tau)) for _ in range(18)]

        # Precompute top-left SILENT V2 logo & shield region [92:196, 102:536] for real-time holographic sheen & aura
        self._ly1, self._ly2 = 92, 196
        self._lx1, self._lx2 = 102, 536
        logo_crop = self._backdrop_rgb[self._ly1:self._ly2, self._lx1:self._lx2].astype(np.float32)
        lh, lw, _ = logo_crop.shape
        self._l_gx, self._l_gy = np.meshgrid(
            np.arange(lw, dtype=np.float32),
            np.arange(lh, dtype=np.float32),
        )
        # Mask bright cyan/white pixels of the triangular shield and "SILENT V2" text so sheen only illuminates emblem
        logo_luma = (0.25 * logo_crop[:, :, 0] + 0.45 * logo_crop[:, :, 1] + 0.30 * logo_crop[:, :, 2]) / 255.0
        self._logo_emblem_mask = np.clip((logo_luma - 0.34) / 0.38, 0.0, 1.0).astype(np.float32)
        # Radial core aura centered on shield keyhole (global 174, 136 -> local 72, 44)
        self._logo_core_r = np.hypot((self._l_gx - 72.0) / 52.0, (self._l_gy - 44.0) / 44.0)
        self._logo_core_aura = np.exp(-(self._logo_core_r ** 2) * 1.65).astype(np.float32)
        self._logo_sparks = [
            (float(rng.uniform(118, 518)), float(rng.uniform(106, 188)), float(rng.uniform(0.7, 1.6)), float(rng.uniform(0, math.tau)))
            for _ in range(14)
        ]

    def reload_backdrop(self) -> None:
        backdrop_path = _get_assets_dir() / "hologram_backdrop.webp"
        if backdrop_path.exists():
            self._backdrop_rgb = np.array(Image.open(backdrop_path).convert("RGB"), dtype=np.uint8)
            self._brain_crop_rgb = self._backdrop_rgb[self._by1:self._by2, self._bx1:self._bx2].copy()
            self._eye_left_crop = self._backdrop_rgb[236:524, 518:752].copy()
            self._eye_right_crop = self._backdrop_rgb[236:524, 932:1180].copy()

    def _render_rotating_brain_patch(self, rotation: float, phase: float) -> np.ndarray:
        """Apply continuous subtle 3D rotational parallax & energy pulse to the top-center brain artwork."""
        yaw = math.sin(rotation) * 6.5
        pitch = math.cos(rotation * 0.7) * 2.5
        bh, bw, _ = self._brain_crop_rgb.shape
        bnx = (self._b_gx - bw * 0.5) / (bw * 0.40)
        z_surf = np.sqrt(np.clip(1.0 - bnx * bnx, 0.0, 1.0))
        dx = (-yaw * z_surf * self._brain_falloff).astype(np.float32)
        dy = (-pitch * z_surf * self._brain_falloff).astype(np.float32)
        warped = cv2.remap(
            self._brain_crop_rgb,
            np.clip(self._b_gx + dx, 0, bw - 1),
            np.clip(self._b_gy + dy, 0, bh - 1),
            interpolation=cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_REFLECT_101,
        )
        wave = (1.0 + 0.12 * np.sin(self._b_gx * 0.045 - phase * 2.6) * self._brain_falloff)[..., None].astype(np.float32)
        return np.clip(warped.astype(np.float32) * wave, 0, 255).astype(np.uint8)

    @staticmethod
    def _ripple_eye_patch(patch: np.ndarray, phase: float) -> np.ndarray:
        """Apply gentle water-ripple wave + subtle holographic scanning light to an eye hologram patch."""
        h, w, _ = patch.shape
        gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
        # Soft edge falloff so borders never shift
        nx = (gx - w * 0.5) / (w * 0.48)
        ny = (gy - h * 0.5) / (h * 0.48)
        falloff = np.clip(1.0 - np.maximum(np.abs(nx), np.abs(ny)) ** 3, 0.0, 1.0)
        dx = (np.sin(gy * 0.055 - phase * 2.4) * 1.6 * falloff).astype(np.float32)
        dy = (np.cos(gx * 0.045 + phase * 1.9) * 1.2 * falloff).astype(np.float32)
        warped = cv2.remap(patch, np.clip(gx + dx, 0, w - 1), np.clip(gy + dy, 0, h - 1), cv2.INTER_LINEAR)
        scan_y = (h * 0.5) + (h * 0.42) * math.sin(phase * 1.1)
        scan_band = np.exp(-((gy - scan_y) / 26.0) ** 2)[..., None].astype(np.float32) * falloff[..., None]
        cyan = np.array([0.0, 185.0, 255.0], dtype=np.float32).reshape((1, 1, 3))
        return np.clip(warped.astype(np.float32) + scan_band * cyan * 0.13, 0, 255).astype(np.uint8)

    def _apply_logo_sheen_and_aura(self, canvas: np.ndarray, phase: float, audio_level: float) -> None:
        """Apply diagonal holographic light-sheen sweep across 'SILENT V2' and pulsing shield-core aura."""
        roi = canvas[self._ly1:self._ly2, self._lx1:self._lx2].astype(np.float32)
        lw = self._lx2 - self._lx1

        # 1. Breathing cyan-electric core aura on the V2 shield keyhole (intensifies with voice/audio)
        pulse = 0.5 + 0.5 * math.sin(phase * 2.6)
        aura_strength = (0.14 + 0.14 * pulse + min(0.28, audio_level * 0.35)) * self._logo_core_aura
        # 2. Diagonal glass-sheen beam sweeping across the shield & "SILENT V2" title every ~3s
        sweep_pos = ((phase * 0.42) % 1.45) * (lw + 140.0) - 70.0
        diag_coord = self._l_gx - 0.55 * self._l_gy
        sheen_band = np.exp(-((diag_coord - sweep_pos) / 26.0) ** 2).astype(np.float32)
        sheen_strength = sheen_band * self._logo_emblem_mask * 0.72

        cyan_aura = np.array([20.0, 215.0, 255.0], dtype=np.float32).reshape((1, 1, 3))
        white_sheen = np.array([210.0, 248.0, 255.0], dtype=np.float32).reshape((1, 1, 3))
        roi += aura_strength[..., None] * cyan_aura + sheen_strength[..., None] * white_sheen
        canvas[self._ly1:self._ly2, self._lx1:self._lx2] = np.clip(roi, 0, 255).astype(np.uint8)

    def _draw_logo_vector_fx(self, draw: ImageDraw.ImageDraw, phase: float, audio_level: float) -> None:
        """Draw animated perimeter energy tracer, rotating cyber-reticle, and micro-sparks on the SILENT V2 logo."""
        cx, cy = 174, 136
        boost = min(1.0, audio_level * 1.4)

        # 1. Dual counter-rotating holographic reticle arcs around the V2 shield
        deg_cw = int((phase * 58.0) % 360)
        deg_ccw = int((-phase * 42.0) % 360)
        for off in (0, 180):
            draw.arc([cx - 48, cy - 46, cx + 48, cy + 46], start=deg_cw + off, end=deg_cw + off + 52, fill=(75, 238, 255, int(135 + 65 * boost)), width=2)
        for off in (45, 225):
            draw.arc([cx - 56, cy - 53, cx + 56, cy + 53], start=deg_ccw + off, end=deg_ccw + off + 38, fill=(0, 190, 255, 110), width=1)

        # 2. Glowing electric tracer comet running smoothly around the exact triangular shield perimeter
        verts = [(114.0, 108.0), (234.0, 108.0), (174.0, 186.0)]
        segs = [(verts[0], verts[1]), (verts[1], verts[2]), (verts[2], verts[0])]
        seg_lens = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in segs]
        perim = sum(seg_lens)

        def _pt_at(dist: float) -> tuple[float, float]:
            d = dist % perim
            for (a, b), sl in zip(segs, seg_lens):
                if d <= sl:
                    t = d / max(1e-5, sl)
                    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
                d -= sl
            return verts[0]

        head_d = (phase * 72.0) % perim
        tail_pts = [_pt_at(head_d - k * 4.2) for k in range(12)]
        for k in range(len(tail_pts) - 1):
            a_seg = int(230 * (1.0 - k / len(tail_pts)))
            draw.line([tail_pts[k], tail_pts[k + 1]], fill=(130, 248, 255, a_seg), width=2 if k < 4 else 1)
        hx, hy = tail_pts[0]
        draw.ellipse([hx - 5, hy - 5, hx + 5, hy + 5], fill=(40, 225, 255, 110))
        draw.ellipse([hx - 2.5, hy - 2.5, hx + 2.5, hy + 2.5], fill=(235, 255, 255, 245))

        # 3. Pulsing shield core dot & sliding cyan accent bar under "SILENT V2"
        core_r = 3.0 + 1.8 * (0.5 + 0.5 * math.sin(phase * 3.8)) + 1.8 * boost
        draw.ellipse([cx - core_r * 2.2, cy - core_r * 2.2, cx + core_r * 2.2, cy + core_r * 2.2], fill=(0, 215, 255, 75))
        draw.ellipse([cx - core_r, cy - core_r, cx + core_r, cy + core_r], fill=(215, 252, 255, 210))

        bar_x = 264 + int(((phase * 0.45) % 1.0) * 215)
        draw.line([(bar_x, 191), (bar_x + 42, 191)], fill=(120, 246, 255, 220), width=2)

        # 4. Subtle rising holographic energy micro-sparks across the logo header
        for sx0, sy0, spd, sph in self._logo_sparks:
            cur_y = 188.0 - ((188.0 - sy0 + phase * 18.0 * spd) % 82.0)
            cur_x = sx0 + math.sin(phase * 1.9 + sph) * 3.2
            a_sp = int(175 * math.sin(((188.0 - cur_y) / 82.0) * math.pi))
            if a_sp > 24:
                draw.ellipse([cur_x - 1.5, cur_y - 1.5, cur_x + 1.5, cur_y + 1.5], fill=(175, 250, 255, a_sp))

    def render_frame(
        self,
        dashboard: Any = None,
        out_path: str | Path | None = None,
        override_state: dict | None = None,
        dt: float | None = None,
        **_kw: Any,
    ) -> Image.Image:
        """Render the complete 1672x941 holographic command center frame."""
        st = dict(override_state or {})
        if dt is not None:
            self._auto_phase = getattr(self, "_auto_phase", 0.0) + float(dt) * 4.0
            self._auto_rot = (getattr(self, "_auto_rot", 0.0) + float(dt) * 140.0) % 360.0
        metrics = GLOBAL_METRICS.refresh()

        voice_state = str(st.get("voice_state") or (getattr(dashboard, "_voice_state", "LISTENING") if dashboard else "LISTENING")).upper()
        mic_muted = bool(st.get("muted", getattr(dashboard, "_mic_muted", False) if dashboard else False))
        mic_level = float(st.get("mic_level", getattr(dashboard.visual, "mic_level", 0.35) if dashboard and hasattr(dashboard, "visual") else 0.35))
        base_rot = float(getattr(dashboard.visual, "_rotation", 0.0)) if dashboard and hasattr(dashboard, "visual") else 0.0
        base_phase = float(getattr(dashboard.visual, "_phase", 0.0)) if dashboard and hasattr(dashboard, "visual") else 0.0
        default_rot = (base_rot + getattr(self, "_auto_rot", 0.0)) % 360.0
        default_phase = base_phase + getattr(self, "_auto_phase", 0.0)
        rotation = float(st.get("rotation", default_rot))
        phase = float(st.get("phase", default_phase))
        voice_label = st.get("voice_label") or (dashboard.voice_combo.currentText() if dashboard and hasattr(dashboard, "voice_combo") else "Female (Natural)")
        volume_pct = int(st.get("volume_pct", dashboard.volume_slider.value() if dashboard and hasattr(dashboard, "volume_slider") else 80))
        anim_quality = str(st.get("animation_quality") or (getattr(dashboard, "_animation_quality", "high") if dashboard else "high")).lower()

        # 1. Base holographic command center canvas (matches Silent V2 Cyberpunk AI Dashboard.png)
        canvas = self._backdrop_rgb.copy()

        # 2. Top-Center 3D rotating brain patch at [68:292, 650:1025]
        if anim_quality != "low":
            canvas[self._by1:self._by2, self._bx1:self._bx2] = self._render_rotating_brain_patch(rotation=rotation, phase=phase)

        # 3. Rippling & Holographic-Scanning Background Eye Artwork on left & right of avatar
        self.eye_engine.step(0.04 if dt is None else float(dt))
        if anim_quality != "low":
            canvas[236:524, 518:752] = self._ripple_eye_patch(self._eye_left_crop, phase)
            canvas[236:524, 932:1180] = self._ripple_eye_patch(self._eye_right_crop, phase + 0.6)

        # 4. Central Female AI Avatar with facial illumination, natural blink & real audio lipsync at [245:855, 540:1130]
        av_ctrl = (
            dashboard.avatar_visual.controller
            if (dashboard is not None and hasattr(dashboard, "avatar_visual") and hasattr(dashboard.avatar_visual, "controller"))
            else self.avatar_engine
        )
        has_override = ("mouth_openness" in st) or ("blink" in st)
        if not has_override:
            av_ctrl.step()
        if "mouth_openness" in st:
            av_ctrl.mouth_openness = float(st["mouth_openness"])
            av_ctrl._target_openness = float(st["mouth_openness"])
        if "mouth_width" in st:
            av_ctrl.mouth_width = float(st["mouth_width"])
            av_ctrl._target_width = float(st["mouth_width"])
        if "blink" in st:
            av_ctrl.blink_amount = float(st["blink"])
        av_rgba = av_ctrl.render_rgba(step=False, glow_phase=phase)
        ah, aw, _ = av_rgba.shape
        by = int(round(av_ctrl.breath_offset_y * 0.35))
        sx = int(round(av_ctrl.head_sway_x * 0.35))
        y1 = max(0, min(941 - ah, 245 + by))
        x1 = max(0, min(1672 - aw, 540 + sx))
        roi = canvas[y1:y1 + ah, x1:x1 + aw].astype(np.float32)
        alpha = (av_rgba[:, :, 3:4].astype(np.float32)) / 255.0
        canvas[y1:y1 + ah, x1:x1 + aw] = np.clip(
            roi * (1.0 - alpha) + av_rgba[:, :, :3].astype(np.float32) * alpha, 0, 255
        ).astype(np.uint8)

        # 4b. Animated SILENT V2 top-left logo holographic sheen & shield-core aura
        if anim_quality != "low":
            self._apply_logo_sheen_and_aura(canvas, phase=phase, audio_level=av_ctrl.audio_level)

        pil_img = Image.fromarray(canvas)
        draw = ImageDraw.Draw(pil_img, "RGBA")

        if anim_quality != "low":
            self._draw_logo_vector_fx(draw, phase=phase, audio_level=av_ctrl.audio_level)

        # 5. Brain Neural Network Sparks, Electric Arcs & Holographic Platform Currents
        cx_b, cy_b = 836, 175
        active_nodes: list[tuple[int, int, float]] = []
        for s_idx, (nx0, ny0, n_ph) in enumerate(self._brain_nodes):
            ang = rotation * 0.85 + n_ph
            px = int(cx_b + nx0 * math.cos(ang * 0.5))
            py = int(cy_b + ny0 + 3.0 * math.sin(phase * 1.6 + s_idx))
            pulse = 0.5 + 0.5 * math.sin(phase * 3.1 + s_idx * 0.7)
            if pulse > 0.48:
                active_nodes.append((px, py, pulse))

        if anim_quality != "low":
            for i_n, (x_a, y_a, p_a) in enumerate(active_nodes):
                for x_b, y_b, p_b in active_nodes[i_n + 1:i_n + 4]:
                    dist = math.hypot(x_a - x_b, y_a - y_b)
                    if dist < 56.0:
                        link_a = int((1.0 - dist / 56.0) * 95.0 * min(p_a, p_b))
                        draw.line([(x_a, y_a), (x_b, y_b)], fill=(35, 205, 255, link_a), width=1)

        for px, py, pulse in active_nodes:
            r_s = int(2 + 2.2 * pulse)
            draw.ellipse([px - r_s * 2, py - r_s * 2, px + r_s * 2, py + r_s * 2], fill=(0, 205, 255, int(80 * pulse)))
            draw.ellipse([px - r_s, py - r_s, px + r_s, py + r_s], fill=(215, 254, 255, int(235 * pulse)))

        # Controlled electric sparks & subtle electrical arcs around brain & avatar platform
        if anim_quality != "low":
            for a_i, seed in enumerate(self._arc_seeds):
                arc_pulse = 0.5 + 0.5 * math.sin(phase * 3.6 + seed * 3.0 + a_i)
                if arc_pulse < 0.68:
                    continue
                if a_i < 8:
                    theta = seed + rotation * 0.6
                    ax = cx_b + int(155 * math.cos(theta))
                    ay = cy_b + int(62 * math.sin(theta))
                else:
                    side = -1 if a_i % 2 == 0 else 1
                    ax = 836 + side * int(145 + (a_i * 19) % 125)
                    ay = 655 + int((a_i * 29) % 135)
                pts = [(ax, ay)]
                for seg in range(1, 5):
                    jx = ax + int(math.sin(phase * 5.0 + seed * 7.0 + seg * 2.1) * 8.0)
                    jy = ay + seg * 7
                    pts.append((jx, jy))
                draw.line(pts, fill=(95, 232, 255, int(165 * arc_pulse)), width=1)

            for p_i, (px0, py0, spd, p_ph) in enumerate(self._platform_particles):
                if anim_quality == "balanced" and p_i % 2 == 1:
                    continue
                cur_y = 815.0 - ((815.0 - py0 + phase * 26.0 * spd) % 305.0)
                cur_x = px0 + math.sin(phase * 1.5 + p_ph) * 6.0
                alpha_p = int(165 * math.sin(((815.0 - cur_y) / 305.0) * math.pi))
                if alpha_p > 20:
                    draw.line([(cur_x, cur_y), (cur_x, cur_y + 8 * spd)], fill=(0, 195, 255, alpha_p // 2), width=1)
                    draw.ellipse([cur_x - 2, cur_y - 2, cur_x + 2, cur_y + 2], fill=(165, 248, 255, alpha_p))

            # Animated circular energy currents on the holographic platform base (cx=836, cy=812)
            for ring_k in range(2):
                rx_p = 235 + ring_k * 42
                ry_p = 18 + ring_k * 5
                start_deg = int((phase * 65.0 * (1 if ring_k == 0 else -1) + ring_k * 90) % 360)
                draw.arc(
                    [836 - rx_p, 812 - ry_p, 836 + rx_p, 812 + ry_p],
                    start=start_deg,
                    end=start_deg + 110,
                    fill=(80, 238, 255, 175),
                    width=2,
                )

            # Reactor Core rotating energy wave at bottom-left (cx=232, cy=840)
            rc_r = int(18 + 20 * ((phase * 0.65) % 1.0))
            rc_a = int(170 * (1.0 - ((phase * 0.65) % 1.0)))
            draw.ellipse([232 - rc_r, 840 - rc_r, 232 + rc_r, 840 + rc_r], outline=(90, 235, 255, rc_a), width=2)

        # Fonts
        f_val = _load_font(15, bold=True)
        f_small = _load_font(12, bold=True)
        f_mic_on = _load_font(22, bold=True)
        f_listen = _load_font(17, bold=False)

        # 6. Top-Right Active Provider & Model Bar (Provider: x=1112..1238, y=132..160; Model: x=1254..1435, y=132..160)
        try:
            from core.api_manager import API_MANAGER
            p_cfg = API_MANAGER.get_provider()
            prov_short = str(p_cfg.get("name", "Gemini")).replace("Google ", "").split("(")[0].strip()
            mod_short = str(p_cfg.get("model", "gemini-2.5-flash")).strip()
        except Exception:
            prov_short, mod_short = "Gemini", "gemini-2.5-flash"

        if prov_short.lower() != "gemini" or mod_short != "gemini-2.5-flash":
            draw.rounded_rectangle([1110, 128, 1228, 162], radius=4, fill=(4, 15, 32, 255))
            draw.text((1114, 136), f"Provider: {prov_short[:10]}", font=f_small, fill=(230, 248, 255, 255))
            draw.rounded_rectangle([1252, 128, 1430, 162], radius=4, fill=(4, 15, 32, 255))
            draw.text((1258, 136), f"Model: {mod_short[:18]}", font=f_small, fill=(95, 230, 255, 255))

        # Top-Right animated audio spectrum bars (x=1482..1632, y=134..206)
        bar_heights = [18, 36, 70, 52, 42, 34, 62, 68, 56, 38, 46, 32, 22, 58, 26, 16]
        draw.rectangle([1478, 132, 1638, 207], fill=(2, 10, 24, 240))
        for b_i, base_h in enumerate(bar_heights):
            bx = 1482 + b_i * 9
            mod = 0.76 + 0.24 * math.sin(phase * 1.9 + b_i * 0.55)
            bh = int(max(8, min(72, base_h * mod)))
            draw.rounded_rectangle([bx, 206 - bh, bx + 5, 206], radius=2, fill=(0, 212, 255, 245))

        # 7. Bottom-Left Mic Status 'ON' + Green real microphone waveform (x=312..525, y=660..702)
        if mic_muted or voice_state == "SLEEPING":
            draw.rectangle([308, 658, 526, 704], fill=(2, 11, 24, 245))
            if mic_muted:
                draw.text((312, 668), "OFF", font=f_mic_on, fill=(255, 85, 110, 255))
            else:
                draw.text((312, 668), "SLP", font=f_mic_on, fill=(255, 195, 70, 255))
            for m_i in range(22):
                mx = 368 + m_i * 7
                draw.rounded_rectangle([mx, 695, mx + 4, 698], radius=1, fill=(45, 255, 90, 180))

        # 8. Bottom-Center Listening Panel (overwrite only when state differs from 'Listening... Speak now...')
        if mic_muted or voice_state != "LISTENING":
            listen_map = {
                "SPEAKING": "Speaking...",
                "THINKING": "Processing...",
                "PROCESSING": "Processing...",
                "IDLE": "Idle · Ready",
                "MUTED": "Microphone Muted",
                "SLEEPING": "Sleeping... Tap Wake",
                "CONNECTING": "Connecting to SILENT V2...",
                "ERROR": "Error / Disconnected",
                "CHECK CONNECTION": "Error / Disconnected",
            }
            center_txt = "Microphone Muted" if mic_muted else listen_map.get(voice_state, "Listening... Speak now...")
            draw.rectangle([715, 825, 975, 858], fill=(2, 9, 22, 250))
            draw.text((740, 831), center_txt, font=f_listen, fill=(230, 250, 255, 255))

        # 9. Right System Status dynamic values (inside SYSTEM STATUS card x=1385..1465, y=282..444)
        draw.rectangle([1385, 282, 1466, 444], fill=(3, 12, 27, 250))
        sys_vals = [
            (288, f"{metrics['cpu_percent']:.0f}%", (110, 235, 255, 255)),
            (332, f"{metrics['ram_percent']:.0f}%", (110, 235, 255, 255)),
            (376, metrics["net_status"], (50, 255, 110, 255) if metrics["net_online"] else (255, 90, 110, 255)),
            (420, metrics["uptime_hms"], (50, 255, 110, 255)),
        ]
        for sy, val_str, vcol in sys_vals:
            bbox = draw.textbbox((0, 0), val_str, font=f_val)
            tw = bbox[2] - bbox[0]
            draw.text((1460 - tw, sy), val_str, font=f_val, fill=vcol)

        # 10. Right Voice Options dynamic dropdown text & volume slider (only overwrite when changed from defaults)
        if str(voice_label).strip() and str(voice_label).strip() != "Female (Natural)":
            draw.rounded_rectangle([1254, 660, 1432, 694], radius=4, fill=(3, 13, 28, 250))
            draw.text((1262, 669), str(voice_label)[:20], font=f_small, fill=(235, 250, 255, 255))

        if volume_pct != 80:
            draw.rectangle([1250, 710, 1475, 742], fill=(3, 12, 26, 250))
            sl_x1, sl_x2, sl_y = 1255, 1420, 726
            draw.rounded_rectangle([sl_x1, sl_y - 3, sl_x2, sl_y + 3], radius=3, fill=(12, 45, 78, 255))
            knob_x = int(sl_x1 + (sl_x2 - sl_x1) * (max(0, min(100, volume_pct)) / 100.0))
            draw.rounded_rectangle([sl_x1, sl_y - 3, knob_x, sl_y + 3], radius=3, fill=(0, 220, 255, 255))
            draw.ellipse([knob_x - 8, sl_y - 8, knob_x + 8, sl_y + 8], fill=(70, 235, 255, 255), outline=(210, 252, 255, 255), width=2)
            draw.text((1432, 718), f"{volume_pct}%", font=f_small, fill=(230, 248, 255, 255))

        if out_path is not None:
            out_p = Path(out_path)
            out_p.parent.mkdir(parents=True, exist_ok=True)
            pil_img.save(out_p, "PNG")
        return pil_img


_COMPOSITOR: HolographicSceneCompositor | None = None


def get_compositor(assets_dir: Path | None = None) -> HolographicSceneCompositor:
    global _COMPOSITOR
    if _COMPOSITOR is None:
        _COMPOSITOR = HolographicSceneCompositor()
    return _COMPOSITOR


def render_command_center_frame(
    out_path: str | Path,
    dashboard: Any = None,
    override_state: dict | None = None,
    dt: float | None = None,
    **_kw: Any,
) -> Path:
    comp = get_compositor()
    comp.render_frame(dashboard=dashboard, out_path=out_path, override_state=override_state, dt=dt)
    return Path(out_path)
