# Controlling the Desk with the Cover

Your desk also appears as a **cover** entity, named after the desk itself —
the device's main control. A cover works in dashboards, scenes, automations,
and voice assistants ("open the desk", "set the desk to 50%"), which the
height number alone does not.

## What open, close, and stop do

- **Open** moves the desk to its **top height limit**.
- **Close** moves the desk to its **bottom limit**.
- **Stop** cancels the move — the same as the **Stop** button.

Open and close are *targeted* moves: the desk travels to the limit and stops
on its own. They are not continuous "keep moving up/down" controls — for an
intermediate height, use the Height Setpoint number. Pressing **Open** or
**Close** while the desk is already moving retargets it to the top or bottom.

## Position

The cover's **position** (0-100%) maps across the desk's **effective height
limits** — the limits the desk reports, or the 500-1300 mm fallback until it
does. 0% is the bottom limit, 100% the top. Setting a position moves the desk
to the height matching that percentage.

## States

- While a commanded move (open, close, or set position) is in progress, the
  cover shows **opening** or **closing**, depending on the direction.
- Moves made from the desk's **keypad** update the position but not the
  opening/closing state: the desk's firmware does not report motion or
  direction, so the integration cannot see uncommanded moves.
- With no height reported yet, the cover is **unknown**.
- While the desk is disconnected, the cover is **unavailable**, like the
  other entities — and it comes back on its own once the desk reconnects.

## Rejected moves

Like the Height Setpoint number, a cover move is rejected (with a clear
error) when a move command is already in flight or the desk reports itself
locked. See [Setting a Custom Height](setting-a-custom-height.md) for the
details.

The cover and the Height Setpoint number drive the same move mechanism; they
are two views of the same control. Nothing about the existing entities
changes when the cover appears.