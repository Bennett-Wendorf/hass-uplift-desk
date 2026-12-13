# What changed (for users upgrading)

If you are upgrading the Uplift Desk integration, here is what improves for
you. No configuration changes are required — existing setups keep working as
they are.

- **New: the desk as a cover.** Your desk now also appears as a **cover**
  entity, named after the desk itself. **Open** moves the desk to its top
  height limit, **close** to its bottom limit, **Stop** cancels a move, and
  you can set the desk to a **position** (0-100%) across its height range.
  The cover shows *opening*/*closing* while a commanded move is in progress;
  moves made from the desk's keypad update the position but not the
  opening/closing state. The Height Setpoint number and preset buttons are
  unchanged — the cover is an additional way to control the desk. See
  [Controlling the Desk with the Cover](desk-cover.md).

- **Height Setpoint is now a true target display.** The **Height Setpoint**
  number shows the height you commanded while the desk is moving toward it,
  and returns to *unknown* when the desk arrives, the move is interrupted
  (keypad or preset), or the desk disconnects. Previously it mirrored the
  desk's live height, so the target you typed was immediately replaced by the
  moving desk's position. The **Height** sensor remains the live position.

- **Height Setpoint: move the desk to any height.** A new **Height Setpoint**
  number entity lets you command the desk to move to any height you type in —
  not just the four presets. The entity shows the height you commanded while
  the desk moves toward it, and its allowed range follows the desk's
  configured height limits.

- **Automatic reconnection.** The desk now reconnects by itself after a
  Bluetooth (BLE) drop. Previously, once the link fell the desk stayed "dead
  but connected" until you restarted Home Assistant or reloaded the
  integration. Recovery is now automatic, on a short, bounded wait (5 s → 10 s
  → 20 s → 30 s between attempts).

- **Honest availability.** The height sensor and preset buttons now correctly
  show as **unavailable** while the desk is disconnected, instead of freezing
  on a stale value while still claiming to be available. They come back
  automatically the moment the desk reconnects — no action needed.

- **Self-healing "connected but broken" state.** A connected client whose GATT
  service set is empty or partial (a known Bluetooth-stack race) is now
  detected early and recovered from automatically — the integration clears the
  stale stack cache and reconnects once — instead of failing deep inside a
  command with a confusing error.

- **Clean "retrying" state at startup.** If the desk is unreachable when Home
  Assistant starts (or when the integration is loaded/reloaded), the config
  entry now shows a **"retrying"** state rather than a hard, permanent failure.
  It activates automatically as soon as the desk is reachable.

- **Press-to-reconnect still works.** Preset buttons can still be pressed
  while the desk is disconnected; doing so triggers an on-demand reconnect and
  applies the preset once the desk is back.

For details on the reconnect timeline and how to read the new log lines, see
[Disconnect & Reconnect Behavior](disconnect-reconnect-behavior.md) and
[Troubleshooting](troubleshooting.md). For the new Height Setpoint entity,
see [Setting a Custom Height](setting-a-custom-height.md).
