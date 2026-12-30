# thezuk

thezuk is a BitTorrent client for macOS. Paste a magnet link, pick a folder and track parallel downloads with a live speed graph. Pause and resume transfers across restarts.

![thezuk showing the magnet field, destination and transfer filters](preview.png)

**Source preview** · macOS 14+ · Apple silicon and Intel

This download includes source code and a local build script. The engine and interface have been tested on Linux. The macOS bundle still needs testing on a Mac.

## Build on your Mac

1. Use macOS 14 or newer on Apple silicon or Intel. Install the [Python 3.12.10 macOS universal2 installer](https://www.python.org/downloads/release/python-31210/). If you already have Python 3.12, skip this step.
2. Unzip the project. Double-click **Build thezuk.command** inside the folder. To run from Terminal instead, type `cd `, drag the extracted folder into Terminal, press Return, then run `bash "Build thezuk.command"`.
3. The script downloads dependencies into an isolated environment, bundles the app with PyInstaller and checks the local signature. Finder selects **dist/thezuk.app** when done. Drag it into Applications.

This is a local build for personal use. It has no Apple Developer ID or notarization. The build requires internet access. Rebuilding replaces the generated app in dist.

## Download

Choose a folder, paste a magnet link and press Return or click **Download**. The selected path applies to future transfers. Each torrent gets a separate subfolder to prevent collisions. **Show folder** opens it in Finder. **Remove** forgets a transfer and keeps its files, including partial files.

BitTorrent requests different blocks from several peers concurrently and verifies pieces before completion. The speed graph shows recent download throughput. Rates use decimal bytes per second. The app sets no download bandwidth cap. Speed depends on peers, seeders, disk and network capacity. If a magnet stays at Finding peers, check the network and whether the torrent has active peers.

Only download material you have permission to share. Other peers can see your IP address. The app can upload pieces during downloading and pauses completed transfers on the next status update. Quit to stop network activity. Magnet links, paths and resume data are kept locally under ~/Library/Application Support/thezuk. Protect that directory if your links contain private tracker tokens.

## Tests

Run `QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest -v` after building. Tests use a generated local torrent and loopback connections with public discovery disabled. The Linux tests cover the transfer engine and Qt controls. A Mac is required to verify Finder integration, Dock artwork and the final app bundle.

## License

The original thezuk code and artwork are available under the [MIT License](LICENSE). Third-party dependencies retain their own licenses. Review the licensing terms for [Qt for Python](https://doc.qt.io/qtforpython-6/licenses.html), [libtorrent](https://www.libtorrent.org/) and [PyInstaller](https://pyinstaller.org/en/stable/license.html) before redistributing bundled apps.
