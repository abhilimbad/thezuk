# thezuk

thezuk is a BitTorrent client for macOS. Paste a magnet link, pick a folder and track parallel downloads with a live speed graph. Pause and resume transfers across restarts.

## Download for macOS 14 or later

**[Apple silicon (.dmg)](https://github.com/abhilimbad/thezuk/releases/download/v0.2.0/thezuk-Apple-Silicon.dmg)** &nbsp; · &nbsp; **[Intel (.dmg)](https://github.com/abhilimbad/thezuk/releases/download/v0.2.0/thezuk-Intel.dmg)**

1. Open **Apple menu → About This Mac**. Choose Apple silicon for an Apple M-series chip, or Intel for an Intel processor.
2. Open the downloaded disk image and drag **thezuk** to **Applications**.
3. Eject the disk image and launch **thezuk** from Applications. Python and the torrent engine are bundled.

The app uses an ad hoc signature and hasn’t been notarized by Apple. If macOS blocks the first launch because the developer cannot be verified, check the [release and checksums](https://github.com/abhilimbad/thezuk/releases/tag/v0.2.0). If you trust the download, follow [Apple’s instructions for opening an app](https://support.apple.com/en-us/102445) under **System Settings → Privacy & Security → Open Anyway**.

![thezuk showing the magnet field, destination and transfer filters](preview.png)

## Using thezuk

Choose a folder, paste a magnet link and press Return or click **Download**. The selected path applies to future transfers. Each torrent gets a separate subfolder to prevent collisions. **Show folder** opens it in Finder. **Remove** forgets a transfer and keeps its files, including partial files.

BitTorrent requests different blocks from several peers concurrently and verifies pieces before completion. The speed graph shows recent download throughput. Rates use decimal bytes per second. The app sets no download bandwidth cap. Speed depends on peers, seeders, disk and network capacity. If a magnet stays at Finding peers, check the network and whether the torrent has active peers.

Only download material you have permission to share. Other peers can see your IP address. The app can upload pieces during downloading and pauses completed transfers on the next status update. Quit to stop network activity. Magnet links, paths and resume data are kept locally under ~/Library/Application Support/thezuk. Protect that directory if your links contain private tracker tokens.

## Optional build from source

1. Use macOS 14 or newer on Apple silicon or Intel. Install the [Python 3.12.10 macOS universal2 installer](https://www.python.org/downloads/release/python-31210/). If you already have Python 3.12, skip this step.
2. Unzip the project. Double-click **Build thezuk.command** inside the folder. To run from Terminal instead, type `cd `, drag the extracted folder into Terminal, press Return, then run `bash "Build thezuk.command"`.
3. The script downloads dependencies into an isolated environment, bundles the app with PyInstaller and checks the local signature. Finder selects **dist/thezuk.app** when done. Drag it into Applications.

This is a local build for personal use. It has no Apple Developer ID or notarization. The build requires internet access. Rebuilding replaces the generated app in dist.

## Tests

Run `QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest -v` after building. Tests use a generated local torrent and loopback connections with public discovery disabled. The [Mac workflow](https://github.com/abhilimbad/thezuk/actions/workflows/mac.yml) runs the tests on both architectures, verifies each disk image, mounts it and launches the packaged app in an isolated test session.

## License

The original thezuk code and artwork are available under the [MIT License](LICENSE). Third-party dependencies retain their own licenses. Review the licensing terms for [Qt for Python](https://doc.qt.io/qtforpython-6/licenses.html), [libtorrent](https://www.libtorrent.org/) and [PyInstaller](https://pyinstaller.org/en/stable/license.html) before redistributing bundled apps.
