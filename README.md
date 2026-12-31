# thezuk

A Mac BitTorrent app that lets you **see a download happen**. Choose the files you want, watch pieces arrive from different peers, and see why a transfer might be waiting.

## Download for macOS 14 or later

**[Apple silicon (.dmg)](https://github.com/abhilimbad/thezuk/releases/download/v0.3.0/thezuk-Apple-Silicon.dmg)** &nbsp; · &nbsp; **[Intel (.dmg)](https://github.com/abhilimbad/thezuk/releases/download/v0.3.0/thezuk-Intel.dmg)**

1. Open **Apple menu → About This Mac**. Choose Apple silicon for an Apple M-series chip, or Intel for an Intel processor.
2. Open the downloaded disk image and drag **thezuk** to **Applications**.
3. Eject the disk image and launch **thezuk** from Applications. Python and the torrent engine are bundled.

The app uses an ad hoc signature and hasn’t been notarized by Apple. If macOS blocks the first launch because the developer cannot be verified, check the [release and checksums](https://github.com/abhilimbad/thezuk/releases/tag/v0.3.0). If you trust the download, follow [Apple’s instructions for opening an app](https://support.apple.com/en-us/102445) under **System Settings → Privacy & Security → Open Anyway**.

![A local transfer in thezuk as a second peer joins and the piece map fills in](thezuk-demo.gif)

**Try it without a magnet link.** With an empty queue, click **Try a local transfer**. Your Mac creates a temporary 12 MiB file. One local peer starts sending it, then a second joins after five seconds or when you click **+ Second peer**. Close the demo to clear the temporary files. This recording shows a real transfer between speed-limited local peers, so the rates don’t predict internet performance.

## Using thezuk

1. **Add a magnet.** Paste or drop a link, or open it with thezuk on macOS. Review it before you start. Choose a destination folder. Each transfer gets a separate subfolder.
2. **Choose what to keep.** Click **Download** for the whole torrent. For individual files, check **Choose files first**, click **Get file list** and wait for the **Ready** tab. Open **Choose files**, filter the list and compare your selection with available space. BitTorrent pieces can span file boundaries, so some bytes from unchecked files may be transferred too.
3. **Watch the pieces arrive.** Click **Piece map** on an active transfer. Gold indicates work in progress and blue marks verified data. Large torrents group neighboring pieces. The map covers the entire torrent, so skipped sections can stay blank even when your selection is complete.
4. **Pick up where you left off.** The app remembers pauses and file choices. **Show folder** opens the download in Finder. **Remove** clears the entry and leaves your files on disk. Completed entries stay offline after restart.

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
