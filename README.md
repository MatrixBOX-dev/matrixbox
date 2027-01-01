# MatrixBOX

This is the official source code for the [MatrixBOX][matrixbox.app] firmware,
the OS running on the device. In addition to the firmware, this also contains
all official apps for the device.

## Set up the device

There are a few ways to set up the device - see the webpage for all options (https://matrixbox.app/)

### Bluetooth

1. Power on the device
2. Go to: https://matrixbox.app/bt

### Wireless setup

1. Scan the QR code on the screen, or connect to the WiFi shown next to it (e.g. `matrixbox-0a1`)
2. The setup page opens by itself on most phones. If not, browse to: 192.168.4.1

## Making custom apps

1. The device runs [CircuitPython], a fork of Python for microcontrollers
2. To get an idea of how to program an app you can study the provided apps like
   [time] or [paint], in the [matrixbox-apps] repository
3. A new app is recognized on the device as a directory in the `/apps` folder
   (e.g. `/apps/appname`) with a `__init__.py` file inside. Apps in the root
   folder (`/appname`, from systems before v1.020, or copied there by hand)
   still work and are taken into `/apps` when the device starts, over a copy
   that is already there; third party apps stay in the root folder. An app
   cannot be called `apps`, `fonts` or `lib`
4. Fonts shared by several apps are in the [matrixbox-fonts] repository and go to `/fonts` on the
   device: an app lists the ones it uses in its version file and they are
   installed with it (see the [matrixbox-fonts] README). The system fonts
   (`font_mini`, `font_small`, `font_large`) stay in `/lib`
5. Follow the [app design guide](./docs/app-design.md) so the app looks and
   behaves like the others, on the LEDs and on its web page
6. To make or edit apps, use the built-in agent with an Anthropic API key or point any local coding agent to /system_prompt.md for context

## Recover your device

If you lose access to your device, e.g. by files getting corrupted while
transferring, you can recover it either via our flashing tool: https://matrixbox.app/flash

### ⚠️ Flash your device

The code can be flashed onto a MatrixBOX at [matrixbox.app/flash][flash]. Follow
the instructions on the page.

## Contribute

If you wish to contribute to this project, simply open a PR here. You can also
reach us at

- Our <a href="https://discord.gg/aXs7csnxU2"> Discord server</a>
- [@matrixbox.app] on Instagram
- [matrixbox.app]
- [info@matrixbox.app][email]

## Other resources

- [matrixbox-simulator] - A tool to emulate the device in your terminal
  including host the web server locally. Helps speed up app development and
  preview web content
- [gif-resizer] - A tool to resize GIF's so they can render properly on the
  device
- [tools] - A collection of tools and helper files
- [Home Assistant integration][matrixbox-homeassistant] - Control the board from
  Home Assistant and show values from your home on it
- [The board's local API](./docs/local-api.md) - The HTTP routes the board
  answers on your own network, for scripts and home automation


[@matrixbox.app]: https://www.instagram.com/matrixbox.online
[CircuitPython]: https://circuitpython.org/
[matrixbox-apps]: https://github.com/MatrixBOX-dev/matrixbox-apps
[matrixbox-fonts]: https://github.com/MatrixBOX-dev/matrixbox-fonts
[matrixbox-homeassistant]: https://github.com/MatrixBOX-dev/matrixbox-homeassistant
[time]: https://github.com/MatrixBOX-dev/matrixbox-apps/tree/main/time
[paint]: https://github.com/MatrixBOX-dev/matrixbox-apps/tree/main/paint
[PuTTY]: https://en.wikipedia.org/wiki/PuTTY
[`boot.py`]: ./boot.py
[email]: mailto:info@matrixbox.app
[flash]: https://matrixbox.app/flash
[gif-resizer]: https://github.com/MatrixBOX-dev/gif-resizer
[matrixbox-simulator]: https://github.com/MatrixBOX-dev/simulator
[matrixbox.app]: https://matrixbox.app
[tools]: https://github.com/MatrixBOX-dev/matrixbox-tools
