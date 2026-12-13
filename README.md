<!--
*** This readme is inspired by the Best-README-Template available at https://github.com/othneildrew/Best-README-Template. Thanks to othneildrew for the inspiration!
-->


<!-- PROJECT SHIELDS -->
<!--
*** I'm using markdown "reference style" links for readability.
*** Reference links are enclosed in brackets [ ] instead of parentheses ( ).
*** See the bottom of this document for the declaration of the reference variables
*** for contributors-url, forks-url, etc. This is an optional, concise syntax you may use.
*** https://www.markdownguide.org/basic-syntax/#reference-style-links
-->
[![Contributors][contributors-shield]][contributors-url]
[![Stargazers][stars-shield]][stars-url]
[![Issues][issues-shield]][issues-url]
[![MIT License][license-shield]][license-url]
<!-- [![Forks][forks-shield]][forks-url] -->



<!-- PROJECT LOGO -->
<br />
<p align="center">
  <h1 align="center">HASS Uplift Desk</h3>

  <p align="center">
    An integration for Home Assistant to control Uplift standing desks
    <br />
    <a href="https://github.com/Bennett-Wendorf/hass-uplift-desk"><strong>Explore the docs »</strong></a>
    <br />
    <br />
    <a href="https://github.com/Bennett-Wendorf/hass-uplift-desk/issues">Report Bug</a>
    ·
    <a href="https://github.com/Bennett-Wendorf/hass-uplift-desk/issues">Request Feature</a>
  </p>
</p>



<!-- TABLE OF CONTENTS -->
<details open="open">
  <summary>Table of Contents</summary>
  <ol>
    <li><a href="#about-the-project">About The Project</a></li>
    <li><a href="#getting-started">Getting Started</a></li>
    <li><a href="#contributing">Contributing</a></li>
    <li><a href="#license">License</a></li>
    <li><a href="#contact">Contact</a></li>
    <li><a href="#acknowledgements">Acknowledgements</a></li>
  </ol>
</details>



<!-- ABOUT THE PROJECT -->
## About The Project

This is an **UNOFFICIAL** Home Assistant integration for control of Uplift Desk standing desks over Bluetooth Low Energy (BLE). For this library to work, you must have the [Uplift Bluetooth Adapter](https://www.upliftdesk.com/bluetooth-adapter-for-uplift-desk/?15775=12278) installed in a compatible desk. See their website for a better understanding of desk compatibility. 

This integration relies on the uplift-ble Python package, which can be found on [PyPi](https://pypi.org/project/uplift-ble/) and [GitHub](https://github.com/librick/uplift-ble). Please head over there if you have issues related to that library or would like to contribute to functionality :)

> Note: When using this project, no other device can be connected to the desk or it will be undiscoverable. This means that the Uplift Desk app needs to be either disconnected or closed for this application to work.

> Presets can be programmed from Home Assistant with the **Save Height as Preset** buttons (see [Saving Presets](#saving-presets)).

The integration currently provides up to 16 entities:
1. A sensor for the current height of the desk. This will update automatically as your desk is moving, though it is not instantaneous and should not be relied on for safety.
2. A button to move the desk to its configured preset 1.
3. A button to move the desk to its configured preset 2.
4. A disabled-by-default button to move supported desks to configured preset 3.
5. A disabled-by-default button to move supported desks to configured preset 4.
6. A number to move the desk to a specific height (the Height Setpoint).
7. A cover that controls the desk as a cover: open moves the desk to its top height limit, close to its bottom limit, and a position (0-100%) across the desk's height range can be set.
8. A Stop button to stop movement and cancel pending preset or height requests.
9. A configuration button to save the desk's current height as preset 1.
10. A configuration button to save the desk's current height as preset 2.
11. A disabled-by-default configuration button to save a supported desk's current height as preset 3.
12. A disabled-by-default configuration button to save a supported desk's current height as preset 4.
13. A diagnostic sensor for the height stored in preset 1.
14. A diagnostic sensor for the height stored in preset 2.
15. A disabled-by-default diagnostic sensor for the height stored in preset 3 on supported desks.
16. A disabled-by-default diagnostic sensor for the height stored in preset 4 on supported desks.

Preset 3 and 4 buttons and sensors are currently limited to the verified `0x00FF`,
`0xFE60`, and `0xFF00` connected GATT profiles. Some V3 adapters advertise
`0x00FF` during discovery but expose `0xFF00` after connecting.


<!-- Getting Started -->
## Getting Started

### Install via HACS
This is the easiest way to install HASS Uplift Desk. Click the button below to get started!

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Bennett-Wendorf&repository=hass-uplift-desk&category=integration)

### Fallback Height Unit

Most desks report their display units. If a desk does not, open the
integration's configuration options and select a fallback of centimeters or
inches matching the desk's keypad setting. Choose no fallback to leave height
unknown until the desk reports its units. A unit reported by the desk always
takes precedence over the fallback. Saving a changed option reloads the
integration to apply it.

Existing entries retain the previous centimeters behavior during upgrade. If
the desk keypad displays inches, change the fallback option after upgrading.
New entries start with no fallback. Changing this option does not change the
keypad's units or move the desk.


### Bluetooth Startup Recovery

The **Query units and limits on connect** option is enabled by default. Turn it
off for desks that do not support those queries. With it disabled, startup and
reconnection only subscribe to notifications; height stays unknown until the
desk reports it. Select a fallback height unit if the desk does not report its
units. Explicit preset, height setpoint, and Stop actions remain available.

If notification subscription times out, the integration attempts to clear the
desk's service cache through the selected Bluetooth backend before disconnecting
and retrying once. This allows ESPHome proxies to clear their own cached GATT
services; a local BlueZ cache clear alone cannot do that. A second subscription
timeout is reported to Home Assistant. Cancellation and unload do not trigger
another connection attempt.

### Stop Movement

Each desk has an enabled-by-default **Stop** button alongside its preset
controls. Press it in Home Assistant, or use `button.press` from an automation
or Companion, targeting that desk's Stop entity. It cancels pending preset and
height setpoint requests and clears the displayed height target. No height
reading is required.

```yaml
action: button.press
target:
  entity_id: button.your_desk_stop
```

Use the actual Stop entity ID from your desk's device page. Development versions
that used `uplift_desk.stop` should update their callers to `button.press`;
the custom action is replaced by this button.

Stop uses the existing Bluetooth connection and skips wake packets and
notification waits. The button stays available during reconnects so it can
cancel pending movement. If the desk is disconnected, the action reports that
no Stop packet was sent and does not queue a delayed Stop for a later reconnect.
An explicit preset or height setpoint request made after Stop can still move
the desk. Keep the physical keypad available; Bluetooth Stop is not an
emergency-stop circuit.

### Saving Presets

The desk can only store its *current* height in a preset; there is no command
to store an arbitrary number. To program a preset from Home Assistant:

1. Move the desk to the height you want, for example with the **Height
   Setpoint** number or the keypad.
2. Wait for the desk to stop, then press the **Save Height as Preset** button
   for the slot you want. These buttons are on the device page under
   *Configuration*.

On [supported desks](#about-the-project), presets 3 and 4 have the same
buttons and sensors. They are disabled by default, like the **Move to Preset
3** and **4** buttons, so enable them on the device page first.

Saving is refused while a Height Setpoint is pending, within a
couple of seconds of a preset recall, or while it is still reporting height
changes, because the desk would store wherever it happened to be. If the desk
stopped short of a Height Setpoint, press **Stop** to clear it. It is also
refused when the desk reports its height without identifying its units; set a
[fallback height unit](#fallback-height-unit) so movement can be tracked. Stop
cancels a save that has not been sent yet. Presets saved this way are stored
on the desk's Bluetooth adapter, so the keypad and the **Move to Preset**
buttons use them too. This also fixes recall on desks programmed only through
the Uplift phone app, which keeps its presets on the phone.

The **Preset Height** diagnostic sensors show what
the desk reports for each slot. The desk reports presets as raw numbers whose
units vary by firmware, so the integration picks the reading that fits within
the desk's height limits, uses the desk's display unit to break a tie, and
leaves the sensor unknown when it still cannot tell. After a save, the sensor
is unknown until the desk reports the new value; with **Query units and limits
on connect** enabled, the integration asks the desk to re-report its presets
right after each save.

<!-- CONTRIBUTING -->
## Contributing

Contributions are what make the open source community such an amazing place to be learn, inspire, and create. Any contributions you make are **greatly appreciated**.

1. Fork the Project
2. Create your Feature Branch (`git checkout -b feature/AmazingFeature`)
3. Commit your Changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the Branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

If you find an issue in existing code, feel free to use the above procedure to generate a change, or open an [issue](https://github.com/Bennett-Wendorf/hass-uplift-desk/issues) for me to fix it.

<!-- CONTRIBUTORS -->
## Contributors

[![Contributors](https://contrib.rocks/image?repo=Bennett-Wendorf/hass-uplift-desk)](https://github.com/Bennett-Wendorf/hass-uplift-desk/graphs/contributors)

<!-- LICENSE -->
## License

Distributed under the MIT License. See `LICENSE` for more information.



<!-- CONTACT -->
## Contact

Bennett Wendorf - [Website](https://bennettwendorf.dev/) - bennett@bennettwendorf.dev



<!-- ACKNOWLEDGEMENTS -->
## Acknowledgements
* [Img Shields](https://shields.io)
* [uplift-ble](https://github.com/librick/uplift-ble)


<!-- MARKDOWN LINKS & IMAGES -->
<!-- https://www.markdownguide.org/basic-syntax/#reference-style-links -->
[contributors-shield]: https://img.shields.io/github/contributors/bennett-Wendorf/hass-uplift-desk.svg?style=flat&color=informational
[contributors-url]: https://github.com/Bennett-Wendorf/hass-uplift-desk/graphs/contributors
[forks-shield]: https://img.shields.io/github/forks/bennett-Wendorf/hass-uplift-desk.svg?style=flat
[forks-url]: https://github.com/Bennett-Wendorf/hass-uplift-desk/network/members
[stars-shield]: https://img.shields.io/github/stars/bennett-Wendorf/hass-uplift-desk.svg?style=flat&color=yellow
[stars-url]: https://github.com/Bennett-Wendorf/hass-uplift-desk/stargazers
[issues-shield]: https://img.shields.io/github/issues/bennett-Wendorf/hass-uplift-desk.svg?style=flat&color=red
[issues-url]: https://github.com/Bennett-Wendorf/hass-uplift-desk/issues
[license-shield]: https://img.shields.io/github/license/bennett-Wendorf/hass-uplift-desk.svg?style=flat
[license-url]: https://github.com/Bennett-Wendorf/hass-uplift-desk/blob/main/LICENSE
