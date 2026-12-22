import asyncio
import io
import math
import os
import shutil
import struct
import tempfile
import wave
from typing import ClassVar, Mapping, Optional, Sequence

from typing_extensions import Self

from viam.components.generic import Generic
from viam.logging import getLogger
from viam.proto.app.robot import ComponentConfig
from viam.proto.common import ResourceName
from viam.resource.base import ResourceBase
from viam.resource.registry import Registry, ResourceCreatorRegistration
from viam.resource.types import Model, ModelFamily
from viam.utils import ValueTypes, struct_to_dict

LOGGER = getLogger(__name__)

SAMPLE_RATE_HZ = 44100
# short fade in/out so the tone doesn't click/pop at the start and end --
# audible otherwise on a plain sine wave that starts/stops at a nonzero
# amplitude
FADE_S = 0.02

DEFAULT_FREQUENCY_HZ = 1000.0
DEFAULT_DURATION_S = 7.0
DEFAULT_VOLUME = 0.5
DEFAULT_ALSA_DEVICE = "default"


def _generate_tone_wav(frequency_hz: float, duration_s: float, volume: float) -> bytes:
    """A single sustained sine tone, mono 16-bit PCM, as an in-memory WAV
    file -- stdlib only (wave/struct/math), no numpy/scipy dependency for
    what's otherwise a one-function job."""
    num_samples = int(SAMPLE_RATE_HZ * duration_s)
    fade_samples = max(1, int(SAMPLE_RATE_HZ * FADE_S))
    amplitude = max(0.0, min(1.0, volume)) * 32767

    samples = bytearray()
    for i in range(num_samples):
        t = i / SAMPLE_RATE_HZ
        value = math.sin(2 * math.pi * frequency_hz * t)
        if i < fade_samples:
            value *= i / fade_samples
        elif i > num_samples - fade_samples:
            value *= (num_samples - i) / fade_samples
        samples += struct.pack("<h", int(value * amplitude))

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)  # 16-bit
        wav.setframerate(SAMPLE_RATE_HZ)
        wav.writeframes(bytes(samples))
    return buf.getvalue()


class ToneSpeaker(Generic):
    MODEL: ClassVar[Model] = Model(ModelFamily("david", "audio"), "tone-speaker")

    @classmethod
    def new(cls, config: ComponentConfig, dependencies: Mapping[ResourceName, ResourceBase]) -> Self:
        speaker = cls(config.name)
        speaker._play_task = None
        speaker.reconfigure(config, dependencies)
        return speaker

    @classmethod
    def validate_config(cls, config: ComponentConfig) -> Sequence[str]:
        attrs = struct_to_dict(config.attributes)
        for key in ("default_frequency_hz", "default_duration_s", "volume"):
            if key in attrs and not isinstance(attrs[key], (int, float)):
                raise Exception(f"{key} must be a number")
        return []

    def reconfigure(self, config: ComponentConfig, dependencies: Mapping[ResourceName, ResourceBase]):
        attrs = struct_to_dict(config.attributes)
        self._alsa_device = str(attrs.get("alsa_device", DEFAULT_ALSA_DEVICE))
        self._default_frequency_hz = float(attrs.get("default_frequency_hz", DEFAULT_FREQUENCY_HZ))
        self._default_duration_s = float(attrs.get("default_duration_s", DEFAULT_DURATION_S))
        self._volume = float(attrs.get("volume", DEFAULT_VOLUME))

    async def _play(self, frequency_hz: float, duration_s: float) -> None:
        aplay = shutil.which("aplay")
        if aplay is None:
            LOGGER.warning("aplay not found on PATH -- install alsa-utils to play tones")
            return

        wav_bytes = _generate_tone_wav(frequency_hz, duration_s, self._volume)
        fd, path = tempfile.mkstemp(suffix=".wav")
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(wav_bytes)
            proc = await asyncio.create_subprocess_exec(
                aplay, "-q", "-D", self._alsa_device, path,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.PIPE,
            )
            _, stderr = await proc.communicate()
            if proc.returncode != 0:
                LOGGER.warning(
                    f"aplay exited {proc.returncode} on device {self._alsa_device!r}: "
                    f"{stderr.decode(errors='replace').strip()}"
                )
        except Exception:
            LOGGER.exception("tone playback raised an unhandled exception")
        finally:
            try:
                os.remove(path)
            except OSError:
                pass

    async def do_command(
        self,
        command: Mapping[str, ValueTypes],
        *,
        timeout: Optional[float] = None,
        **kwargs,
    ) -> Mapping[str, ValueTypes]:
        if "play_tone" in command:
            params = command["play_tone"] if isinstance(command["play_tone"], Mapping) else {}
            frequency_hz = float(params.get("frequency_hz", self._default_frequency_hz))
            duration_s = float(params.get("duration_s", self._default_duration_s))

            if shutil.which("aplay") is None:
                return {"ok": False, "warning": "aplay not found -- install alsa-utils"}

            # deliberately does not queue/stack a second tone on top of one
            # already playing -- cheap USB audio chips often can't open the
            # device twice at once anyway, and two overlapping overflow
            # alerts don't need two overlapping tones to both be heard.
            if self._play_task is not None and not self._play_task.done():
                return {"ok": True, "started": False, "reason": "already playing"}

            self._play_task = asyncio.create_task(self._play(frequency_hz, duration_s))
            return {"ok": True, "started": True, "frequency_hz": frequency_hz, "duration_s": duration_s}

        if "stop" in command:
            if self._play_task is not None and not self._play_task.done():
                self._play_task.cancel()
                return {"ok": True, "stopped": True}
            return {"ok": True, "stopped": False}

        if "list_devices" in command:
            aplay = shutil.which("aplay")
            if aplay is None:
                return {"ok": False, "warning": "aplay not found -- install alsa-utils"}
            proc = await asyncio.create_subprocess_exec(
                aplay, "-L",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await proc.communicate()
            if proc.returncode != 0:
                return {"ok": False, "warning": stderr.decode(errors="replace").strip()}
            return {"ok": True, "devices": stdout.decode(errors="replace")}

        return {"error": "no recognized key; use play_tone / list_devices / stop"}

    async def close(self):
        if self._play_task is not None:
            self._play_task.cancel()
            self._play_task = None


Registry.register_resource_creator(
    Generic.API,
    ToneSpeaker.MODEL,
    ResourceCreatorRegistration(ToneSpeaker.new, ToneSpeaker.validate_config),
)
