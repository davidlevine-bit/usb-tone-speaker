# usb-tone-speaker

Viam `generic` component wrapping a plain USB Audio Class speaker (no
special protocol -- any "USB Audio Port" input speaker works, driverless on
Linux) as a self-contained alert-tone player. Generates a sustained sine
tone in memory (stdlib only, no numpy) and plays it through the configured
ALSA device via `aplay`. Another component (e.g. `app`) calls `do_command`
on this one to trigger a tone, the same way it already calls into the
stack light for lights/buzzer.

## Config

```json
{
  "alsa_device": "default",
  "default_frequency_hz": 1000,
  "default_duration_s": 7,
  "volume": 0.5
}
```

All fields optional.

- `alsa_device` (default `"default"`) -- the `aplay -D` device name. If the
  USB speaker isn't picked up as the system default, use `list_devices`
  (below) to find its real name (e.g. `plughw:CARD=...`) and set it here.
- `default_frequency_hz` (default `1000`) -- tone pitch in Hz, used when a
  `play_tone` call doesn't override it.
- `default_duration_s` (default `7`) -- how long the tone plays, used when
  a `play_tone` call doesn't override it.
- `volume` (default `0.5`) -- 0.0-1.0, relative amplitude of the generated
  tone (not a system/ALSA mixer level).

## do_command

- `{"play_tone": {}}` -- plays a tone using the configured defaults.
  Returns immediately (`{"ok": true, "started": true, ...}`); playback
  happens in the background, non-blocking. If a tone is already playing,
  does not stack a second one on top -- returns
  `{"ok": true, "started": false, "reason": "already playing"}`.
- `{"play_tone": {"frequency_hz": 1200, "duration_s": 5}}` -- same, with a
  one-off override.
- `{"stop": {}}` -- cancels a tone currently playing, if any.
- `{"list_devices": {}}` -- returns `aplay -L`'s raw output
  (`{"ok": true, "devices": "..."}`), for finding the right `alsa_device`
  value on a new deployment.

Requires `aplay` (part of `alsa-utils`) to be installed on the host --
nearly always already present on a Debian/Ubuntu-based NUC image. If
missing, `do_command` returns `{"ok": false, "warning": "..."}` rather than
raising.
