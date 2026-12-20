# MatrixBOX

This is the official source code for the [MatrixBOX][matrixbox.app] firmware,
the OS running on the device. In addition to the firmware, this also contains
all official apps for the device.

## Set up the device

There are a few ways to set up the device: over Bluetooth, WiFi or by connecting 
it to a computer as a disk drive.

### Bluetooth

1. Power on the device
2. Go to: https://matrixbox.app/bt

### Wireless setup

1. Scan the QR code on the screen, or connect to the WiFi shown next to it (e.g. `matrixbox-0a1`)
2. The setup page opens by itself on most phones. If not, browse to: 192.168.4.1

### Offline setup

1. Hold down the button while connecting the device to a computer to unlock the file system
2. Manually edit `settings.txt` with your WiFi credentials (`ssid` and `password`)
3. Reboot for the changes to take effect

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
transferring, you can recover it either via our flashing tool or via the console
port.

### ⚠️ Flash your device

The code can be flashed onto a MatrixBOX at [matrixbox.app/flash][flash]. Follow
the instructions on the page.

### Console port

The USB port also works as a serial console straight into CircuitPython, so
you can reach the device even if its filesystem is in a broken state and it
never shows up as a drive.

#### macOS or Linux

List your serial devices to find the one that appeared when you plugged in
the device (`/dev/tty.usbmodem*` on macOS, `/dev/ttyACM*` on Linux), then
connect with `screen`. The baud rate is ignored over USB, but `screen`
requires one, so any value works:

```sh
ls /dev/tty.usbmodem* # or /dev/ttyACM* on Linux
screen /dev/tty.usbmodemC3F0204E994B1 115200
```

#### Windows

Open Device Manager and look under "Ports (COM & LPT)" for the device's COM
port (e.g. `COM3`). Connect to it with a serial terminal such as [PuTTY],
using connection type "Serial" and that COM port; the speed field is ignored
over USB, so any value works.

No third-party app is strictly required: PowerShell can talk to the port
directly via .NET, though it's less pleasant for interactive use than a real
terminal:

```powershell
$port = New-Object System.IO.Ports.SerialPort COM3,115200
$port.Open()
$port.Write("`x03") # Ctrl+C, stop whatever is running
Start-Sleep -Milliseconds 200
$port.WriteLine('open("/unlock", "w").close()')
$port.WriteLine('import microcontroller; microcontroller.reset()')
$port.Close()
```

#### Using the console

Once connected, press Ctrl+C to stop whatever is running and drop into the
REPL, then leave [`boot.py`] the marker file it checks for to unlock the
drive, and reset (the drive's enabled/writable state over USB is fixed at
boot, so this is required either way):

```python
open("/unlock", "w").close()
import microcontroller
microcontroller.reset()
```

## Contribute

If you wish to contribute to this project, simply open a PR here. You can also
reach us at

- Our <a href="https://discord.gg/69WRVDja"> Discord server</a>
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


[@matrixbox.app]: https://www.instagram.com/matrixbox.online
[CircuitPython]: https://circuitpython.org/
[matrixbox-apps]: https://github.com/MatrixBOX-dev/matrixbox-apps
[matrixbox-fonts]: https://github.com/MatrixBOX-dev/matrixbox-fonts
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
