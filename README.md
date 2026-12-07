# Key Air

![Key Air with power, brightness and color-temperature controls for a sample studio light](docs/window.png)

Key Air is an independent desktop controller for the Elgato Key Light Air. It discovers local lights, lets you select one, and controls power, brightness (1–100%) and color temperature (2900–7000 K). Open **Key Air** from the app launcher. You can also run `./keyair` here.

Use the arrow keys on a focused slider for one step, Space on the power switch to toggle it, and Ctrl+R to refresh discovery. Closing the window quits the app. The lightbulb button on the Omarchy bar opens or focuses Key Air and stays available when the window is closed. The window reads device state when it gains focus and every five seconds while active. It sends changes as you move a slider and confirms them with a separate read. On connection loss it drops unconfirmed edits.

## Runtime

The application uses the distribution's Python 3.14, PyQt6, Qt Quick Controls, Qt Network, Qt SVG and the existing Avahi service. It runs from this source directory as your desktop user. Omarchy supplies dependency updates through its package repositories. The application uses zero pip packages, downloaded QML, or bundled shared libraries.

Discovery calls `avahi-browse` for the Elgato service on the local network. Key Air checks the advertised endpoint and product name before enabling edits. Device replies are size- and time-limited. Commands go directly to the selected device over HTTP with redirects disabled. The app starts no TCP or UDP listener. The light's protocol has no authentication or encryption. A device on the same network can impersonate a light or send commands.

## Run and test

```sh
./keyair              # Open the desktop app
./keyair --status     # Print the first discovered light's state as JSON
bin/test              # Run the offscreen UI and protocol tests using a simulated light
```

The desktop installation uses three symlinks into this checkout. To recreate them from a fresh checkout, run these commands in its root directory.

```sh
mkdir -p ~/.local/bin ~/.local/share/applications ~/.local/share/icons/hicolor/scalable/apps
ln -s "$PWD/keyair" ~/.local/bin/keyair
ln -s "$PWD/share/keyair.desktop" ~/.local/share/applications/keyair.desktop
ln -s "$PWD/share/keyair.svg" ~/.local/share/icons/hicolor/scalable/apps/keyair.svg
update-desktop-database ~/.local/share/applications
```

The window sizes itself to its controls. On Omarchy, add `o.window("^keyair$", { float = true, center = true })` to `~/.config/hypr/hyprland.lua` to open it centered and floating.

On Omarchy, enable the optional bar button from the checkout with the commands below.

```sh
mkdir -p ~/.config/omarchy/plugins
ln -s "$PWD/omarchy/agpial.keyair" ~/.config/omarchy/plugins/agpial.keyair
omarchy shell shell rescanPlugins
omarchy plugin enable agpial.keyair --after omarchy.tray
```

The controller code is original Python and QML. The desktop project started with the Omarchy app scaffold. The wire protocol is documented in the [Elgato Key Light API reference](https://github.com/adamesch/elgato-key-light-api).
