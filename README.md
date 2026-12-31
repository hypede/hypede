<p align="center">
  <img src="docs/images/logo.png" alt="HypeDE" width="420">
</p>

<p align="center">
  A Chrome OS–style desktop built on GNOME Shell.<br>
  <a href="README.ru.md">Русский</a> · <a href="https://hypede.github.io">Website</a> · <a href="https://hypede.github.io/wiki/">Wiki</a>
</p>

## Look

<p align="center">
  <img src="docs/images/alpha-lock.webp" alt="Lock screen like ChromeOS" width="760">
  <img src="docs/images/alpha-launcher.webp" alt="Launcher with recent apps" width="760">
  <img src="docs/images/alpha-quick-settings.webp" alt="Quick settings" width="760">
  <img src="docs/images/alpha-snap.webp" alt="Window layout menu" width="760">
  <img src="docs/images/alpha-avatar.webp" alt="Settings: picture and name" width="760">
</p>

HypeDE is a separate session installed next to regular GNOME. No GNOME
package is modified: your login screen gets a “HypeDE” entry, and the normal
GNOME session keeps working as before.

## What's included

- **Shelf** at the bottom, side or top: pinned and running apps, the
  launcher, date, time and status area. It can float, hide under windows,
  and change size and opacity.
- **Launcher**, compact next to the shelf or full screen. Searches apps,
  settings, files in your home folder and the web, and does arithmetic.
- **Quick settings** in the current Chrome OS style: tiles in two columns,
  the enabled ones filled with the accent, thick sliders. The classic round
  buttons in three columns are one switch away in Settings.
- **Window layout menu**: hold the pointer on a window's maximize button for
  half a second to put it on half or two thirds of the screen, make it full
  screen or floating, like in Chrome OS. More layouts are a switch away in
  Settings.
- **Lock screen** with a large clock, battery and load cards and a wave
  animation. Works without GDM too: SDDM, greetd and LightDM.
- **Settings** in Qt/QML. Network (Wi‑Fi, Ethernet, VPN — WireGuard,
  OpenVPN and others from a file or pasted settings), Bluetooth, sound,
  displays, mouse, keyboard, appearance, shelf, lock screen and services are
  HypeDE's own pages; printers and users are KDE modules inside the window.
- **Files** in GTK 4: sidebar and path bar like GNOME Files, tabs and a
  details pane like COSMIC Files, coloured tiles per file type like
  Chrome OS, drag and drop onto folders, the sidebar, the path bar and tabs.
  AppImages become real apps on first run: their own name and icon on the
  shelf and in the launcher, and they can be pinned.
- **AI assistant** (optional): a side panel with Claude, Gemini, Mistral,
  ChatGPT, Grok or DeepSeek. You sign in with your own account on the
  provider's website; no API keys. “Ask” buttons live in the launcher,
  Files and Settings. It can change HypeDE settings — appearance, shelf,
  launcher, windows — only after you confirm, with Undo. It cannot run
  commands.
- **Keyboard control** like a Chromebook: Alt+Shift+L for the shelf,
  Alt+Shift+S for quick settings, Alt+[ and Alt+] to put a window at the
  edge, and a cheat sheet of every shortcut on Ctrl+Alt+/.
- **Extensions and themes from the community** at
  [extensions.hypede.xyz](https://extensions.hypede.xyz/catalog/): an
  account, your own uploads, an antivirus and a moderator check each one.
- Its own icon theme (Material Symbols), sounds, wallpapers and a greeting
  at sign-in. Besides drawn wallpapers there are nature photos and classic
  landscape paintings (authors and licenses in `assets/wallpapers/PHOTOS.md`
  and `assets/wallpapers/CREDITS.md`) — and your own pictures: pick them in
  Settings or drop them onto the wallpaper grid.
- **Liquid Glass**: one switch in Settings turns the shelf, launcher, menus,
  notifications and widgets into glass, with light bending at the edges.
  Windows, menus and the launcher move on springs.
- **Snow in December**: flakes settle on top of windows, the pointer knocks
  them off, and they fall when you move or close a window. Can be turned off.
- **Window overview** with a blurred background: the tray button or Super+W.
  Windows grow out of the icon you clicked; minimized windows flow into
  their shelf icon (genie).
- **Tablet mode**: turns on by itself when a 2-in-1 is folded or the keyboard
  is detached (or from quick settings): full-screen launcher, bigger shelf,
  maximized windows, on-screen keyboard.
- **Edge panel** on the right screen edge with favorite apps and tools, like
  One UI; **floating windows** from the shelf menu, like HyperOS; a
  Nothing-style dot clock and the “Nothing” theme.
- **Your own desktop widgets**: a folder with a `widget.json` that shows text,
  a file or the output of a command (right-click a widget → Add widget →
  Your own widget…).
- Dynamic Island from [DynamicLinux](https://github.com/RBXLU/DynamicLinux):
  a capsule on the shelf with music, downloads, timers and recording; click it
  for the clipboard, a file shelf, OCR, a colour picker, notes and more. It
  follows the HypeDE theme.

## Screenshots

<p align="center">
  <img src="docs/images/settings-light.png" alt="Settings" width="760">
  <img src="docs/images/settings-assistant-dark.png" alt="AI assistant in Settings" width="760">
  <img src="docs/images/quick-settings-dark.png" alt="Quick settings" width="760">
  <img src="docs/images/files-light.png" alt="Files" width="760">
  <img src="docs/images/lock-prompt-dark.png" alt="Lock screen" width="760">
  <img src="docs/images/shelf-left-dark.png" alt="Shelf on the left" width="760">
</p>

## Install HypeDE on Arch Linux and CachyOS

HypeDE 1.0.3 runs on Arch Linux, CachyOS and Arch Linux ARM with GNOME Shell
48–51. Build it from the source:

```bash
git clone https://github.com/hypede/hypede
cd hypede/packaging
makepkg -si
```

Or run one command and pick what to install: the release, a beta, an alpha or
an older version.

```bash
curl -fsSL https://hypede.xyz/install.sh | bash
```

The release comes from the HypeDE repository, which the script adds to
`/etc/pacman.conf`, so HypeDE updates together with the system. Run the command
again, or `hypede-update` on an installed system, to update HypeDE, go back to
an older version, reinstall or remove it. There are options for scripts too,
for example `… | bash -s -- --beta`; `--help` lists them all.

To add the repository by hand, put this at the end of `/etc/pacman.conf`, then
run `sudo pacman -Syu hypede-git`.

```ini
[hypede]
SigLevel = Optional TrustAll
Server = https://github.com/hypede/hypede/releases/download/repo-$arch
```

Older versions keep their package on the [releases page](https://github.com/hypede/alpha-hypede/releases).

Log out and pick the HypeDE session on the login screen.

KDE modules for Settings are optional. When one is missing, its row in
Settings names the package to install:

```bash
sudo pacman -S plasma-nm bluedevil plasma-pa print-manager plasma-workspace \
               plasma-desktop kde-cli-tools flatpak-kcm kinfocenter power-profiles-daemon
```

The AI assistant needs `webkitgtk-6.0`; GTK-style title bars for Qt apps
need `qadwaitadecorations-qt6` (AUR).

## Keys

| Shortcut | Action |
|---|---|
| Super | launcher |
| Super+S | overview |
| Super+L | lock the screen |
| Super+1…9 | open the n-th app on the shelf |
| Super+Space | next keyboard layout |

## How it works

HypeDE keeps its own settings database (`~/.config/dconf/hypede`), so
wallpaper, theme and shelf never mix with regular GNOME. On first sign-in it
copies keyboard layouts, mouse, touchpad, accessibility and shortcuts.

Extensions enabled for regular GNOME are not loaded unless you allow them in
Settings. The session starts only the GNOME services it needs; the file
indexer, GNOME Software and others can be enabled in Settings.

Without GDM, HypeDE creates GNOME's lock screen itself and checks the
password through PAM (`/usr/lib/hypede/hypede-auth`, service
`/etc/pam.d/hypede`).

```
shell/extension/   shell: shelf, launcher, quick settings, lock screen
session/           session startup, systemd units, password check
apps/settings/     Settings (Rust, QML, KCMUtils)
apps/files/        Files (Python, GTK 4)
apps/assistant/    AI assistant (Python, WebKitGTK)
data/              schemas, icons, sounds, wallpapers
tools/             generators for themes, icons, sounds and screenshots
```

## Limitations

- KDE modules that configure KWin, KScreen or PowerDevil do nothing under
  GNOME, so displays, mouse, keyboard and power have HypeDE pages instead.
- Arranging several monitors still opens `gnome-control-center display`.
- Tested on GNOME Shell 50.5 and 51.0 with KDE Frameworks 6.30.

## Support

[Ko-fi](https://ko-fi.com/pycodder)

## License

[GPL-3.0-or-later](LICENSE). Material Symbols icons are Apache 2.0
(`data/icons/HypeDE/LICENSE`). The KDE colour schemes in
`apps/settings/colors/` are based on Breeze. Dynamic Island
(`shell/island/`) is [DynamicLinux](https://github.com/RBXLU/DynamicLinux),
GPL-3.0. Nature photo wallpapers from Wikimedia Commons are CC BY-SA; the
mountain photos by the HypeDE author are CC BY 4.0. Authors and sources are
listed in `assets/wallpapers/PHOTOS.md`.
