"""
Environment Simulator Module - Simulates capture environment conditions.

Provides:
- Time-of-day lighting presets (morning, noon, evening, night)
- Weather-affected captures (rain, fog, dust, humidity)
- Vehicle capture simulation (dashboard camera, truck cabin vibration)
- Indoor/outdoor lighting conditions
- Seasonal ambient variations

Tools: OpenCV, NumPy, Albumentations for image transformations
"""

import math
import random
from dataclasses import dataclass, field
from datetime import datetime, time
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Tuple


class TimeOfDay(Enum):
    """Time of day categories."""

    EARLY_MORNING = "early_morning"  # 5-7 AM
    MORNING = "morning"  # 7-10 AM
    LATE_MORNING = "late_morning"  # 10-12 PM
    NOON = "noon"  # 12-2 PM
    AFTERNOON = "afternoon"  # 2-5 PM
    EVENING = "evening"  # 5-7 PM
    DUSK = "dusk"  # 7-8 PM
    NIGHT = "night"  # 8 PM - 5 AM


class WeatherCondition(Enum):
    """Weather conditions affecting document capture."""

    CLEAR = "clear"
    CLOUDY = "cloudy"
    OVERCAST = "overcast"
    RAINY = "rainy"
    FOGGY = "foggy"
    DUSTY = "dusty"
    HUMID = "humid"
    SMOKY = "smoky"  # Common in Indian cities


class CaptureLocation(Enum):
    """Location categories for capture."""

    OFFICE_INDOOR = "office_indoor"
    WAREHOUSE = "warehouse"
    VEHICLE_CABIN = "vehicle_cabin"
    OUTDOOR_SHADE = "outdoor_shade"
    OUTDOOR_DIRECT = "outdoor_direct"
    SHOP_COUNTER = "shop_counter"
    HOME_INDOOR = "home_indoor"
    FACTORY_FLOOR = "factory_floor"


class Season(Enum):
    """Indian seasons."""

    SUMMER = "summer"  # March-June
    MONSOON = "monsoon"  # July-September
    AUTUMN = "autumn"  # October-November
    WINTER = "winter"  # December-February


@dataclass
class LightingPreset:
    """Lighting condition parameters."""

    name: str
    color_temperature: int  # Kelvin (2700-6500K)
    brightness: float  # 0.0-1.0
    contrast: float  # 0.8-1.5
    shadow_intensity: float  # 0.0-1.0
    highlight_clipping: float  # 0.0-0.3
    color_cast: Tuple[float, float, float]  # RGB multipliers
    noise_level: float  # 0.0-0.5
    vignette_strength: float  # 0.0-0.5


@dataclass
class WeatherEffect:
    """Weather effect parameters."""

    name: str
    visibility_reduction: float  # 0.0-0.8
    moisture_effect: float  # 0.0-1.0 (for rain/fog)
    dust_particles: float  # 0.0-1.0
    haze_intensity: float  # 0.0-0.8
    color_desaturation: float  # 0.0-0.5
    blur_amount: float  # 0.0-3.0 pixels


@dataclass
class VehicleCaptureParams:
    """Vehicle capture simulation parameters."""

    vehicle_type: str  # car, truck, auto_rickshaw, tempo
    vibration_intensity: float  # 0.0-1.0
    motion_blur_direction: float  # angle in degrees
    motion_blur_intensity: float  # 0.0-5.0 pixels
    dashboard_reflection: float  # 0.0-0.5
    windshield_distortion: float  # 0.0-0.3
    cabin_lighting: str  # natural, dome_light, mixed


@dataclass
class EnvironmentConfig:
    """Configuration for environment simulation."""

    enabled: bool = True
    time_of_day_weights: Dict[str, float] = field(
        default_factory=lambda: {
            "early_morning": 0.05,
            "morning": 0.20,
            "late_morning": 0.15,
            "noon": 0.15,
            "afternoon": 0.20,
            "evening": 0.15,
            "dusk": 0.05,
            "night": 0.05,
        }
    )
    weather_weights: Dict[str, float] = field(
        default_factory=lambda: {
            "clear": 0.40,
            "cloudy": 0.20,
            "overcast": 0.15,
            "rainy": 0.10,
            "foggy": 0.05,
            "dusty": 0.05,
            "humid": 0.03,
            "smoky": 0.02,
        }
    )
    location_weights: Dict[str, float] = field(
        default_factory=lambda: {
            "office_indoor": 0.35,
            "warehouse": 0.10,
            "vehicle_cabin": 0.10,
            "outdoor_shade": 0.10,
            "outdoor_direct": 0.05,
            "shop_counter": 0.15,
            "home_indoor": 0.10,
            "factory_floor": 0.05,
        }
    )
    vehicle_capture_probability: float = 0.1
    seasonal_variation: bool = True
    current_month: Optional[int] = None  # Override for testing
    seed: Optional[int] = None


class LightingPresetLibrary:
    """Library of predefined lighting conditions."""

    PRESETS: Dict[str, Dict[str, LightingPreset]] = {
        TimeOfDay.EARLY_MORNING.value: {
            CaptureLocation.OFFICE_INDOOR.value: LightingPreset(
                name="early_morning_office",
                color_temperature=4000,
                brightness=0.6,
                contrast=0.95,
                shadow_intensity=0.4,
                highlight_clipping=0.05,
                color_cast=(1.0, 0.98, 0.95),
                noise_level=0.15,
                vignette_strength=0.1,
            ),
            CaptureLocation.OUTDOOR_DIRECT.value: LightingPreset(
                name="early_morning_outdoor",
                color_temperature=3500,
                brightness=0.7,
                contrast=1.1,
                shadow_intensity=0.6,
                highlight_clipping=0.1,
                color_cast=(1.05, 0.98, 0.90),  # Warm sunrise tint
                noise_level=0.1,
                vignette_strength=0.15,
            ),
            CaptureLocation.VEHICLE_CABIN.value: LightingPreset(
                name="early_morning_vehicle",
                color_temperature=3800,
                brightness=0.55,
                contrast=1.0,
                shadow_intensity=0.5,
                highlight_clipping=0.08,
                color_cast=(1.02, 0.97, 0.92),
                noise_level=0.18,
                vignette_strength=0.2,
            ),
        },
        TimeOfDay.MORNING.value: {
            CaptureLocation.OFFICE_INDOOR.value: LightingPreset(
                name="morning_office",
                color_temperature=5000,
                brightness=0.85,
                contrast=1.0,
                shadow_intensity=0.25,
                highlight_clipping=0.05,
                color_cast=(1.0, 1.0, 1.0),
                noise_level=0.08,
                vignette_strength=0.05,
            ),
            CaptureLocation.SHOP_COUNTER.value: LightingPreset(
                name="morning_shop",
                color_temperature=4500,
                brightness=0.8,
                contrast=1.05,
                shadow_intensity=0.3,
                highlight_clipping=0.08,
                color_cast=(1.0, 0.98, 0.95),
                noise_level=0.1,
                vignette_strength=0.1,
            ),
            CaptureLocation.WAREHOUSE.value: LightingPreset(
                name="morning_warehouse",
                color_temperature=4200,
                brightness=0.6,
                contrast=1.1,
                shadow_intensity=0.5,
                highlight_clipping=0.05,
                color_cast=(0.98, 0.98, 1.0),
                noise_level=0.2,
                vignette_strength=0.15,
            ),
        },
        TimeOfDay.NOON.value: {
            CaptureLocation.OFFICE_INDOOR.value: LightingPreset(
                name="noon_office",
                color_temperature=5500,
                brightness=0.95,
                contrast=1.0,
                shadow_intensity=0.15,
                highlight_clipping=0.03,
                color_cast=(1.0, 1.0, 1.0),
                noise_level=0.05,
                vignette_strength=0.02,
            ),
            CaptureLocation.OUTDOOR_DIRECT.value: LightingPreset(
                name="noon_outdoor_harsh",
                color_temperature=6500,
                brightness=1.0,
                contrast=1.3,
                shadow_intensity=0.8,
                highlight_clipping=0.25,
                color_cast=(1.0, 1.0, 1.02),
                noise_level=0.05,
                vignette_strength=0.1,
            ),
            CaptureLocation.OUTDOOR_SHADE.value: LightingPreset(
                name="noon_shade",
                color_temperature=7000,
                brightness=0.85,
                contrast=0.95,
                shadow_intensity=0.2,
                highlight_clipping=0.05,
                color_cast=(0.98, 0.98, 1.02),  # Slight blue tint
                noise_level=0.08,
                vignette_strength=0.08,
            ),
        },
        TimeOfDay.AFTERNOON.value: {
            CaptureLocation.OFFICE_INDOOR.value: LightingPreset(
                name="afternoon_office",
                color_temperature=5200,
                brightness=0.9,
                contrast=1.0,
                shadow_intensity=0.2,
                highlight_clipping=0.05,
                color_cast=(1.0, 1.0, 0.98),
                noise_level=0.06,
                vignette_strength=0.05,
            ),
            CaptureLocation.FACTORY_FLOOR.value: LightingPreset(
                name="afternoon_factory",
                color_temperature=4800,
                brightness=0.7,
                contrast=1.1,
                shadow_intensity=0.45,
                highlight_clipping=0.1,
                color_cast=(0.98, 0.96, 0.92),
                noise_level=0.15,
                vignette_strength=0.12,
            ),
        },
        TimeOfDay.EVENING.value: {
            CaptureLocation.OFFICE_INDOOR.value: LightingPreset(
                name="evening_office",
                color_temperature=4000,
                brightness=0.75,
                contrast=1.05,
                shadow_intensity=0.35,
                highlight_clipping=0.08,
                color_cast=(1.02, 0.98, 0.92),
                noise_level=0.12,
                vignette_strength=0.1,
            ),
            CaptureLocation.HOME_INDOOR.value: LightingPreset(
                name="evening_home",
                color_temperature=3200,
                brightness=0.65,
                contrast=1.0,
                shadow_intensity=0.4,
                highlight_clipping=0.1,
                color_cast=(1.05, 0.95, 0.85),  # Warm incandescent
                noise_level=0.15,
                vignette_strength=0.15,
            ),
            CaptureLocation.SHOP_COUNTER.value: LightingPreset(
                name="evening_shop",
                color_temperature=3500,
                brightness=0.7,
                contrast=1.1,
                shadow_intensity=0.4,
                highlight_clipping=0.12,
                color_cast=(1.03, 0.97, 0.90),
                noise_level=0.12,
                vignette_strength=0.12,
            ),
        },
        TimeOfDay.NIGHT.value: {
            CaptureLocation.OFFICE_INDOOR.value: LightingPreset(
                name="night_office_fluorescent",
                color_temperature=4500,
                brightness=0.7,
                contrast=1.15,
                shadow_intensity=0.5,
                highlight_clipping=0.15,
                color_cast=(0.98, 1.0, 0.95),  # Slight green from fluorescent
                noise_level=0.18,
                vignette_strength=0.15,
            ),
            CaptureLocation.HOME_INDOOR.value: LightingPreset(
                name="night_home",
                color_temperature=2700,
                brightness=0.5,
                contrast=1.1,
                shadow_intensity=0.6,
                highlight_clipping=0.15,
                color_cast=(1.08, 0.92, 0.80),  # Very warm
                noise_level=0.25,
                vignette_strength=0.25,
            ),
            CaptureLocation.WAREHOUSE.value: LightingPreset(
                name="night_warehouse",
                color_temperature=4000,
                brightness=0.4,
                contrast=1.2,
                shadow_intensity=0.7,
                highlight_clipping=0.1,
                color_cast=(0.95, 0.95, 1.0),
                noise_level=0.35,
                vignette_strength=0.3,
            ),
        },
    }

    @classmethod
    def get_preset(cls, time_of_day: TimeOfDay, location: CaptureLocation) -> LightingPreset:
        """Get lighting preset for time and location combination."""
        time_presets = cls.PRESETS.get(time_of_day.value, {})

        if location.value in time_presets:
            return time_presets[location.value]

        if time_presets:
            return list(time_presets.values())[0]

        return LightingPreset(
            name="default",
            color_temperature=5000,
            brightness=0.8,
            contrast=1.0,
            shadow_intensity=0.3,
            highlight_clipping=0.1,
            color_cast=(1.0, 1.0, 1.0),
            noise_level=0.1,
            vignette_strength=0.1,
        )


class WeatherEffectLibrary:
    """Library of weather effect parameters."""

    EFFECTS: Dict[str, WeatherEffect] = {
        WeatherCondition.CLEAR.value: WeatherEffect(
            name="clear",
            visibility_reduction=0.0,
            moisture_effect=0.0,
            dust_particles=0.0,
            haze_intensity=0.0,
            color_desaturation=0.0,
            blur_amount=0.0,
        ),
        WeatherCondition.CLOUDY.value: WeatherEffect(
            name="cloudy",
            visibility_reduction=0.1,
            moisture_effect=0.0,
            dust_particles=0.0,
            haze_intensity=0.1,
            color_desaturation=0.1,
            blur_amount=0.0,
        ),
        WeatherCondition.OVERCAST.value: WeatherEffect(
            name="overcast",
            visibility_reduction=0.2,
            moisture_effect=0.1,
            dust_particles=0.0,
            haze_intensity=0.2,
            color_desaturation=0.2,
            blur_amount=0.0,
        ),
        WeatherCondition.RAINY.value: WeatherEffect(
            name="rainy",
            visibility_reduction=0.4,
            moisture_effect=0.6,
            dust_particles=0.0,
            haze_intensity=0.3,
            color_desaturation=0.3,
            blur_amount=0.5,
        ),
        WeatherCondition.FOGGY.value: WeatherEffect(
            name="foggy",
            visibility_reduction=0.6,
            moisture_effect=0.4,
            dust_particles=0.0,
            haze_intensity=0.7,
            color_desaturation=0.4,
            blur_amount=1.5,
        ),
        WeatherCondition.DUSTY.value: WeatherEffect(
            name="dusty",
            visibility_reduction=0.4,
            moisture_effect=0.0,
            dust_particles=0.7,
            haze_intensity=0.5,
            color_desaturation=0.2,
            blur_amount=0.3,
        ),
        WeatherCondition.HUMID.value: WeatherEffect(
            name="humid",
            visibility_reduction=0.2,
            moisture_effect=0.5,
            dust_particles=0.0,
            haze_intensity=0.3,
            color_desaturation=0.15,
            blur_amount=0.2,
        ),
        WeatherCondition.SMOKY.value: WeatherEffect(
            name="smoky",
            visibility_reduction=0.5,
            moisture_effect=0.0,
            dust_particles=0.3,
            haze_intensity=0.6,
            color_desaturation=0.35,
            blur_amount=0.8,
        ),
    }

    @classmethod
    def get_effect(cls, condition: WeatherCondition) -> WeatherEffect:
        """Get weather effect parameters."""
        return cls.EFFECTS.get(condition.value, cls.EFFECTS[WeatherCondition.CLEAR.value])


class VehicleCaptureSimulator:
    """Simulates document capture in vehicle environments."""

    VEHICLE_PROFILES: Dict[str, Dict[str, Any]] = {
        "car": {
            "vibration_range": (0.05, 0.15),
            "motion_blur_range": (0.0, 1.5),
            "dashboard_reflection_range": (0.05, 0.2),
            "windshield_distortion_range": (0.0, 0.1),
            "cabin_lighting_options": ["natural", "dome_light", "mixed"],
            "typical_speed_range": (20, 80),  # km/h
        },
        "truck": {
            "vibration_range": (0.2, 0.5),
            "motion_blur_range": (0.5, 3.0),
            "dashboard_reflection_range": (0.1, 0.3),
            "windshield_distortion_range": (0.05, 0.2),
            "cabin_lighting_options": ["natural", "dome_light"],
            "typical_speed_range": (30, 60),
        },
        "auto_rickshaw": {
            "vibration_range": (0.3, 0.6),
            "motion_blur_range": (0.3, 2.0),
            "dashboard_reflection_range": (0.0, 0.1),
            "windshield_distortion_range": (0.0, 0.05),
            "cabin_lighting_options": ["natural"],
            "typical_speed_range": (15, 40),
        },
        "tempo": {
            "vibration_range": (0.25, 0.55),
            "motion_blur_range": (0.4, 2.5),
            "dashboard_reflection_range": (0.05, 0.2),
            "windshield_distortion_range": (0.03, 0.15),
            "cabin_lighting_options": ["natural", "dome_light"],
            "typical_speed_range": (20, 50),
        },
        "delivery_bike": {
            "vibration_range": (0.4, 0.7),
            "motion_blur_range": (0.5, 3.5),
            "dashboard_reflection_range": (0.0, 0.0),
            "windshield_distortion_range": (0.0, 0.0),
            "cabin_lighting_options": ["natural"],
            "typical_speed_range": (15, 50),
        },
    }

    @classmethod
    def generate_params(cls, vehicle_type: Optional[str] = None) -> VehicleCaptureParams:
        """Generate vehicle capture parameters."""
        if vehicle_type is None:
            vehicle_type = random.choice(list(cls.VEHICLE_PROFILES.keys()))

        profile = cls.VEHICLE_PROFILES.get(vehicle_type, cls.VEHICLE_PROFILES["car"])

        vibration = random.uniform(*profile["vibration_range"])
        motion_blur = random.uniform(*profile["motion_blur_range"])
        dashboard_ref = random.uniform(*profile["dashboard_reflection_range"])
        windshield_dist = random.uniform(*profile["windshield_distortion_range"])
        cabin_light = random.choice(profile["cabin_lighting_options"])

        motion_direction = random.uniform(0, 360)

        return VehicleCaptureParams(
            vehicle_type=vehicle_type,
            vibration_intensity=vibration,
            motion_blur_direction=motion_direction,
            motion_blur_intensity=motion_blur,
            dashboard_reflection=dashboard_ref,
            windshield_distortion=windshield_dist,
            cabin_lighting=cabin_light,
        )


class EnvironmentSimulator:
    """
    Main environment simulation engine.

    Generates realistic capture environment parameters for document images.
    """

    def __init__(self, config: Optional[EnvironmentConfig] = None):
        self.config = config or EnvironmentConfig()
        if self.config.seed:
            random.seed(self.config.seed)

        self._current_month = self.config.current_month or datetime.now().month

    def get_current_season(self) -> Season:
        """Determine current season based on month."""
        month = self._current_month

        if month in [3, 4, 5, 6]:
            return Season.SUMMER
        elif month in [7, 8, 9]:
            return Season.MONSOON
        elif month in [10, 11]:
            return Season.AUTUMN
        else:
            return Season.WINTER

    def get_seasonal_weather_weights(self) -> Dict[str, float]:
        """Adjust weather weights based on season."""
        season = self.get_current_season()
        base_weights = self.config.weather_weights.copy()

        if season == Season.MONSOON:
            base_weights["rainy"] = 0.35
            base_weights["humid"] = 0.20
            base_weights["clear"] = 0.15
            base_weights["overcast"] = 0.20
            base_weights["foggy"] = 0.02
            base_weights["dusty"] = 0.01

        elif season == Season.WINTER:
            base_weights["foggy"] = 0.25
            base_weights["clear"] = 0.30
            base_weights["cloudy"] = 0.20
            base_weights["rainy"] = 0.05
            base_weights["dusty"] = 0.08

        elif season == Season.SUMMER:
            base_weights["clear"] = 0.35
            base_weights["dusty"] = 0.20
            base_weights["humid"] = 0.15
            base_weights["smoky"] = 0.05
            base_weights["foggy"] = 0.0
            base_weights["rainy"] = 0.02

        total = sum(base_weights.values())
        return {k: v / total for k, v in base_weights.items()}

    def sample_time_of_day(self) -> TimeOfDay:
        """Sample time of day based on configured weights."""
        times = list(TimeOfDay)
        weights = [self.config.time_of_day_weights.get(t.value, 0.1) for t in times]

        total = sum(weights)
        weights = [w / total for w in weights]

        return random.choices(times, weights=weights)[0]

    def sample_weather(self) -> WeatherCondition:
        """Sample weather condition with seasonal adjustment."""
        if self.config.seasonal_variation:
            weights = self.get_seasonal_weather_weights()
        else:
            weights = self.config.weather_weights

        conditions = list(WeatherCondition)
        condition_weights = [weights.get(c.value, 0.05) for c in conditions]

        total = sum(condition_weights)
        condition_weights = [w / total for w in condition_weights]

        return random.choices(conditions, weights=condition_weights)[0]

    def sample_location(self) -> CaptureLocation:
        """Sample capture location based on configured weights."""
        locations = list(CaptureLocation)
        weights = [self.config.location_weights.get(loc.value, 0.1) for loc in locations]

        total = sum(weights)
        weights = [w / total for w in weights]

        return random.choices(locations, weights=weights)[0]

    def generate_environment_context(self) -> Dict[str, Any]:
        """Generate complete environment context for document capture."""
        time_of_day = self.sample_time_of_day()
        weather = self.sample_weather()
        location = self.sample_location()

        lighting = LightingPresetLibrary.get_preset(time_of_day, location)
        weather_effect = WeatherEffectLibrary.get_effect(weather)

        is_vehicle_capture = location == CaptureLocation.VEHICLE_CABIN or random.random() < self.config.vehicle_capture_probability

        vehicle_params = None
        if is_vehicle_capture:
            vehicle_params = VehicleCaptureSimulator.generate_params()

        adjusted_lighting = self._apply_weather_to_lighting(lighting, weather_effect)

        return {
            "time_of_day": time_of_day.value,
            "weather": weather.value,
            "location": location.value,
            "season": self.get_current_season().value,
            "lighting": {
                "color_temperature": adjusted_lighting.color_temperature,
                "brightness": adjusted_lighting.brightness,
                "contrast": adjusted_lighting.contrast,
                "shadow_intensity": adjusted_lighting.shadow_intensity,
                "highlight_clipping": adjusted_lighting.highlight_clipping,
                "color_cast": adjusted_lighting.color_cast,
                "noise_level": adjusted_lighting.noise_level,
                "vignette_strength": adjusted_lighting.vignette_strength,
            },
            "weather_effects": {
                "visibility_reduction": weather_effect.visibility_reduction,
                "moisture_effect": weather_effect.moisture_effect,
                "dust_particles": weather_effect.dust_particles,
                "haze_intensity": weather_effect.haze_intensity,
                "color_desaturation": weather_effect.color_desaturation,
                "blur_amount": weather_effect.blur_amount,
            },
            "vehicle_capture": {
                "enabled": is_vehicle_capture,
                "params": {
                    "vehicle_type": vehicle_params.vehicle_type,
                    "vibration_intensity": vehicle_params.vibration_intensity,
                    "motion_blur_direction": vehicle_params.motion_blur_direction,
                    "motion_blur_intensity": vehicle_params.motion_blur_intensity,
                    "dashboard_reflection": vehicle_params.dashboard_reflection,
                    "windshield_distortion": vehicle_params.windshield_distortion,
                    "cabin_lighting": vehicle_params.cabin_lighting,
                }
                if vehicle_params
                else None,
            },
            "metadata": {
                "month": self._current_month,
                "generated_at": datetime.now().isoformat(),
            },
        }

    def _apply_weather_to_lighting(self, lighting: LightingPreset, weather: WeatherEffect) -> LightingPreset:
        """Modify lighting based on weather conditions."""
        brightness = lighting.brightness * (1 - weather.visibility_reduction * 0.5)
        contrast = lighting.contrast * (1 - weather.haze_intensity * 0.3)
        noise = lighting.noise_level + weather.moisture_effect * 0.1

        r, g, b = lighting.color_cast
        desat = weather.color_desaturation
        avg = (r + g + b) / 3
        r = r + (avg - r) * desat
        g = g + (avg - g) * desat
        b = b + (avg - b) * desat

        return LightingPreset(
            name=f"{lighting.name}_weather_adjusted",
            color_temperature=lighting.color_temperature,
            brightness=max(0.2, min(1.0, brightness)),
            contrast=max(0.7, min(1.5, contrast)),
            shadow_intensity=lighting.shadow_intensity,
            highlight_clipping=lighting.highlight_clipping + weather.haze_intensity * 0.1,
            color_cast=(r, g, b),
            noise_level=min(0.5, noise),
            vignette_strength=lighting.vignette_strength + weather.visibility_reduction * 0.1,
        )

    def generate_augmentation_params(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Convert environment context to augmentation parameters."""
        lighting = context["lighting"]
        weather = context["weather_effects"]
        vehicle = context["vehicle_capture"]

        params = {
            "brightness_range": (max(0.5, lighting["brightness"] - 0.1), min(1.2, lighting["brightness"] + 0.1)),
            "contrast_range": (max(0.7, lighting["contrast"] - 0.1), min(1.4, lighting["contrast"] + 0.1)),
            "hue_shift_range": self._color_cast_to_hue_shift(lighting["color_cast"]),
            "saturation_range": (max(0.5, 1.0 - weather["color_desaturation"]), min(1.2, 1.0 + 0.1 - weather["color_desaturation"])),
            "gaussian_noise_var_range": (0.0, lighting["noise_level"] * 0.02),
            "gaussian_blur_range": (0.0, max(0.5, weather["blur_amount"])),
            "vignette_strength": lighting["vignette_strength"],
        }

        if vehicle["enabled"] and vehicle["params"]:
            v_params = vehicle["params"]
            params.update(
                {
                    "motion_blur": {
                        "enabled": True,
                        "kernel_size": int(v_params["motion_blur_intensity"] * 5) + 1,
                        "angle": v_params["motion_blur_direction"],
                    },
                    "perspective_distortion": {
                        "enabled": True,
                        "max_shift": v_params["windshield_distortion"] * 50,
                    },
                    "random_shake": {
                        "enabled": True,
                        "max_pixels": int(v_params["vibration_intensity"] * 10),
                    },
                }
            )

        if weather["dust_particles"] > 0.3:
            params["dust_overlay"] = {
                "enabled": True,
                "density": weather["dust_particles"],
                "particle_size_range": (1, 5),
            }

        if weather["moisture_effect"] > 0.3:
            params["moisture_overlay"] = {
                "enabled": True,
                "intensity": weather["moisture_effect"],
                "droplet_probability": weather["moisture_effect"] * 0.5,
            }

        return params

    def _color_cast_to_hue_shift(self, color_cast: Tuple[float, float, float]) -> Tuple[int, int]:
        """Convert RGB color cast to hue shift range."""
        r, g, b = color_cast

        if r > g and r > b:
            shift = int((r - 1.0) * 30)
        elif b > r and b > g:
            shift = int((b - 1.0) * -30)
        else:
            shift = 0

        return (shift - 5, shift + 5)

    def get_preset_for_scenario(self, scenario: str) -> Dict[str, Any]:
        """Get predefined environment for common scenarios."""
        scenarios = {
            "office_scan": {
                "time_of_day": TimeOfDay.MORNING,
                "weather": WeatherCondition.CLEAR,
                "location": CaptureLocation.OFFICE_INDOOR,
            },
            "warehouse_receipt": {
                "time_of_day": TimeOfDay.AFTERNOON,
                "weather": WeatherCondition.DUSTY,
                "location": CaptureLocation.WAREHOUSE,
            },
            "delivery_capture": {
                "time_of_day": TimeOfDay.NOON,
                "weather": WeatherCondition.CLEAR,
                "location": CaptureLocation.VEHICLE_CABIN,
            },
            "shop_invoice": {
                "time_of_day": TimeOfDay.EVENING,
                "weather": WeatherCondition.CLOUDY,
                "location": CaptureLocation.SHOP_COUNTER,
            },
            "monsoon_document": {
                "time_of_day": TimeOfDay.AFTERNOON,
                "weather": WeatherCondition.RAINY,
                "location": CaptureLocation.OUTDOOR_SHADE,
            },
            "winter_foggy": {
                "time_of_day": TimeOfDay.EARLY_MORNING,
                "weather": WeatherCondition.FOGGY,
                "location": CaptureLocation.OUTDOOR_DIRECT,
            },
            "night_home": {
                "time_of_day": TimeOfDay.NIGHT,
                "weather": WeatherCondition.CLEAR,
                "location": CaptureLocation.HOME_INDOOR,
            },
            "factory_floor": {
                "time_of_day": TimeOfDay.AFTERNOON,
                "weather": WeatherCondition.DUSTY,
                "location": CaptureLocation.FACTORY_FLOOR,
            },
        }

        if scenario not in scenarios:
            return self.generate_environment_context()

        preset = scenarios[scenario]
        lighting = LightingPresetLibrary.get_preset(preset["time_of_day"], preset["location"])
        weather_effect = WeatherEffectLibrary.get_effect(preset["weather"])

        is_vehicle = preset["location"] == CaptureLocation.VEHICLE_CABIN
        vehicle_params = VehicleCaptureSimulator.generate_params() if is_vehicle else None

        adjusted_lighting = self._apply_weather_to_lighting(lighting, weather_effect)

        return {
            "time_of_day": preset["time_of_day"].value,
            "weather": preset["weather"].value,
            "location": preset["location"].value,
            "season": self.get_current_season().value,
            "scenario": scenario,
            "lighting": {
                "color_temperature": adjusted_lighting.color_temperature,
                "brightness": adjusted_lighting.brightness,
                "contrast": adjusted_lighting.contrast,
                "shadow_intensity": adjusted_lighting.shadow_intensity,
                "highlight_clipping": adjusted_lighting.highlight_clipping,
                "color_cast": adjusted_lighting.color_cast,
                "noise_level": adjusted_lighting.noise_level,
                "vignette_strength": adjusted_lighting.vignette_strength,
            },
            "weather_effects": {
                "visibility_reduction": weather_effect.visibility_reduction,
                "moisture_effect": weather_effect.moisture_effect,
                "dust_particles": weather_effect.dust_particles,
                "haze_intensity": weather_effect.haze_intensity,
                "color_desaturation": weather_effect.color_desaturation,
                "blur_amount": weather_effect.blur_amount,
            },
            "vehicle_capture": {
                "enabled": is_vehicle,
                "params": {
                    "vehicle_type": vehicle_params.vehicle_type,
                    "vibration_intensity": vehicle_params.vibration_intensity,
                    "motion_blur_direction": vehicle_params.motion_blur_direction,
                    "motion_blur_intensity": vehicle_params.motion_blur_intensity,
                    "dashboard_reflection": vehicle_params.dashboard_reflection,
                    "windshield_distortion": vehicle_params.windshield_distortion,
                    "cabin_lighting": vehicle_params.cabin_lighting,
                }
                if vehicle_params
                else None,
            },
        }


class EnvironmentAugmenter:
    """
    Applies environment-based augmentations to document images.

    This is a specification class - actual augmentation should use
    OpenCV or Albumentations with these parameters.
    """

    @staticmethod
    def get_albumentations_pipeline(params: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Generate Albumentations transform specifications."""
        transforms = []

        brightness_low, brightness_high = params.get("brightness_range", (0.8, 1.2))
        contrast_low, contrast_high = params.get("contrast_range", (0.8, 1.2))

        transforms.append(
            {
                "transform": "RandomBrightnessContrast",
                "params": {
                    "brightness_limit": (brightness_low - 1, brightness_high - 1),
                    "contrast_limit": (contrast_low - 1, contrast_high - 1),
                    "p": 1.0,
                },
            }
        )

        hue_low, hue_high = params.get("hue_shift_range", (-10, 10))
        sat_low, sat_high = params.get("saturation_range", (0.8, 1.2))

        transforms.append(
            {
                "transform": "HueSaturationValue",
                "params": {
                    "hue_shift_limit": (hue_low, hue_high),
                    "sat_shift_limit": (int((sat_low - 1) * 30), int((sat_high - 1) * 30)),
                    "val_shift_limit": 0,
                    "p": 0.8,
                },
            }
        )

        noise_var = params.get("gaussian_noise_var_range", (0.0, 0.01))
        if noise_var[1] > 0:
            transforms.append(
                {
                    "transform": "GaussNoise",
                    "params": {
                        "var_limit": (noise_var[0] * 10000, noise_var[1] * 10000),
                        "p": 0.7,
                    },
                }
            )

        blur_range = params.get("gaussian_blur_range", (0.0, 0.5))
        if blur_range[1] > 0:
            transforms.append(
                {
                    "transform": "GaussianBlur",
                    "params": {
                        "blur_limit": (3, max(3, int(blur_range[1] * 4) * 2 + 1)),
                        "p": 0.5,
                    },
                }
            )

        vignette = params.get("vignette_strength", 0.1)
        if vignette > 0.05:
            transforms.append(
                {
                    "transform": "custom_vignette",
                    "params": {
                        "strength": vignette,
                        "p": 0.8,
                    },
                }
            )

        if "motion_blur" in params and params["motion_blur"]["enabled"]:
            transforms.append(
                {
                    "transform": "MotionBlur",
                    "params": {
                        "blur_limit": params["motion_blur"]["kernel_size"],
                        "p": 0.6,
                    },
                }
            )

        if "random_shake" in params and params["random_shake"]["enabled"]:
            transforms.append(
                {
                    "transform": "ShiftScaleRotate",
                    "params": {
                        "shift_limit": params["random_shake"]["max_pixels"] / 100,
                        "scale_limit": 0,
                        "rotate_limit": 1,
                        "p": 0.5,
                    },
                }
            )

        return transforms

    @staticmethod
    def get_opencv_operations(params: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Generate OpenCV operation specifications."""
        operations = []

        brightness = params.get("brightness_range", (0.8, 1.2))
        contrast = params.get("contrast_range", (0.8, 1.2))

        operations.append(
            {
                "operation": "convertScaleAbs",
                "params": {
                    "alpha": random.uniform(*contrast),
                    "beta": int((random.uniform(*brightness) - 1) * 50),
                },
            }
        )

        color_cast = params.get("lighting", {}).get("color_cast", (1.0, 1.0, 1.0))
        if color_cast != (1.0, 1.0, 1.0):
            operations.append(
                {
                    "operation": "color_balance",
                    "params": {
                        "r_mult": color_cast[0],
                        "g_mult": color_cast[1],
                        "b_mult": color_cast[2],
                    },
                }
            )

        if "dust_overlay" in params and params["dust_overlay"]["enabled"]:
            operations.append(
                {
                    "operation": "add_dust_particles",
                    "params": {
                        "density": params["dust_overlay"]["density"],
                        "size_range": params["dust_overlay"]["particle_size_range"],
                    },
                }
            )

        if "moisture_overlay" in params and params["moisture_overlay"]["enabled"]:
            operations.append(
                {
                    "operation": "add_water_droplets",
                    "params": {
                        "intensity": params["moisture_overlay"]["intensity"],
                        "droplet_prob": params["moisture_overlay"]["droplet_probability"],
                    },
                }
            )

        return operations
