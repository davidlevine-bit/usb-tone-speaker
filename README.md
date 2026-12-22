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
  "volume": 0.5,
  "default_siren_low_hz": 600,
  "default_siren_high_hz": 1200,
  "default_siren_period_s": 1.2
}
```

All fields optional.

- `alsa_device` (default `"default"`) -- the `aplay -D` device name. If the
  USB speaker isn't picked up as the system default, use `list_devices`
  (below) to find its real name (e.g. `plughw:CARD=...`) and set it here.
- `default_frequency_hz` (default `1000`) -- `play_tone` pitch in Hz, used
  when a call doesn't override it.
- `default_duration_s` (default `7`) -- how long a `play_tone`/`play_siren`
  call plays, used when a call doesn't override it.
- `volume` (default `0.5`) -- 0.0-1.0, relative amplitude of the generated
  sound (not a system/ALSA mixer level).
- `default_siren_low_hz` / `default_siren_high_hz` (default `600`/`1200`)
  -- the two ends `play_siren` sweeps between, used when a call doesn't
  override them.
- `default_siren_period_s` (default `1.2`) -- seconds for one full
  low-high-low sweep, used when a call doesn't override it.

## do_command

- `{"play_tone": {}}` -- plays a single sustained tone using the
  configured defaults. Returns immediately (`{"ok": true, "started": true,
  ...}`); playback happens in the background, non-blocking.
- `{"play_tone": {"frequency_hz": 1200, "duration_s": 5}}` -- same, with a
  one-off override.
- `{"play_siren": {}}` -- plays a classic two-tone sweeping siren (like an
  ambulance "hi-lo"), smoothly sweeping between the configured low/high
  frequencies, repeating for the configured duration. Same non-blocking
  behavior as `play_tone`.
- `{"play_siren": {"low_hz": 500, "high_hz": 1500, "period_s": 1.0, "duration_s": 6}}`
  -- same, with a one-off override.
- Neither `play_tone` nor `play_siren` stacks a second sound on top of one
  already playing -- cheap USB audio chips often can't open the device
  twice at once anyway. Returns
  `{"ok": true, "started": false, "reason": "already playing"}` instead.
- `{"stop": {}}` -- cancels a sound currently playing, if any.
- `{"list_devices": {}}` -- returns `aplay -L`'s raw output
  (`{"ok": true, "devices": "..."}`), for finding the right `alsa_device`
  value on a new deployment.

Requires `aplay` (part of `alsa-utils`) to be installed on the host --
nearly always already present on a Debian/Ubuntu-based NUC image. If
missing, `do_command` returns `{"ok": false, "warning": "..."}` rather than
raising.
