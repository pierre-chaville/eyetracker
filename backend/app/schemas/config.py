from __future__ import annotations

from pydantic import BaseModel, Field

# Text-to-speech goes through OpenRouter (see app/services/tts.py).
DEFAULT_TTS_MODEL = "mistralai/voxtral-mini-tts-3-0"
DEFAULT_TTS_VOICE = "fr_marie_happy"


class EyeTrackingConfig(BaseModel):
    """Eye tracking configuration model."""

    eye_used: str = "both"
    dwell_time: float = 2.0
    # Communication grid dwell feedback (ranges mirrored in frontend Setup.vue)
    dwell_feedback: str = "fill_bottom"  # fill_bottom | fill_center | ring
    dwell_start_delay_ms: int = 300  # gaze must stay this long before a cell starts filling
    dwell_grace_ms: int = 250  # gaze may leave a cell this long: progress decays, not reset
    selection_cooldown_ms: int = 750  # no new selection right after one
    selection_sound: bool = True
    capture_sound: bool = True  # tones when the caregiver's sentence capture starts / ends
    show_gaze_cursor: bool = False


class CalibrationConfig(BaseModel):
    """Calibration procedure settings (sizes in % of screen height).

    Ranges are mirrored in frontend/src/utils/calibrationSettings.ts.
    """

    target_animated_diameter_pct: float = Field(12.0, ge=5, le=30)
    target_fixation_diameter_pct: float = Field(5.0, ge=1, le=15)
    detection_radius_pct: float = Field(17.0, ge=5, le=50)
    travel_duration_ms: int = Field(2000, ge=0, le=5000)
    min_fixation_ms: int = Field(400, ge=100, le=3000)
    stabilization_ms: int = Field(500, ge=0, le=3000)
    acquisition_window_ms: int = Field(1000, ge=300, le=5000)
    dispersion_tolerance_pct: float = Field(2.5, ge=0.5, le=15)
    min_valid_ratio_pct: float = Field(75.0, ge=10, le=100)
    inattention_change_s: float = Field(5.0, ge=1, le=60)
    skip_offer_delay_s: float = Field(17.0, ge=3, le=120)
    reward_duration_ms: int = Field(800, ge=200, le=5000)
    test_point_count: int = Field(5, ge=3, le=15)
    reward_sound: bool = True
    show_debug_overlay: bool = False


class ConfigModel(BaseModel):
    """Application configuration model."""

    provider: str = "openai"
    model: str = ""
    temperature: float = 0.7
    communicate_prompt: str = ""
    keyboard_prompt: str = ""
    keyboard_multiple_letters_prompt: str = ""
    prompt_session_analysis: str = ""
    header_height_adjustment: int = 0
    menu_width_adjustment: int = 0
    tts_language: str = "fr"
    tts_model: str = DEFAULT_TTS_MODEL
    tts_provider: str = ""
    tts_voice_name: str = DEFAULT_TTS_VOICE
    tts_speaking_rate: float = 1.0
    eye_tracking: EyeTrackingConfig = EyeTrackingConfig()
    calibration: CalibrationConfig = CalibrationConfig()


class ConfigResponse(BaseModel):
    """Configuration response model."""

    provider: str
    model: str
    temperature: float
    communicate_prompt: str
    keyboard_prompt: str
    keyboard_multiple_letters_prompt: str
    prompt_session_analysis: str
    header_height_adjustment: int
    menu_width_adjustment: int
    tts_language: str
    tts_model: str
    tts_provider: str
    tts_voice_name: str
    tts_speaking_rate: float
    eye_tracking: EyeTrackingConfig
    calibration: CalibrationConfig
