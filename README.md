# Reviving the Kindle Fire HDX 7

Read local EPUBs and PDFs on a 2013 Kindle Fire HDX 7 without an Amazon connection. The original Fire OS stays installed. This guide also covers backing up the device. This is the Android tablet known as **Thor**. The instructions cover Fire OS 4 on Android API 19. The tool checks the model before requesting files and never flashes firmware, roots the device, or runs a restore.

Tested on a Wi-Fi KFTHWI with Android 4.4.3 and Windows. The KFTHWA variant is recognized but untested. The 8.9-inch Apollo and E Ink Kindles need different tools. Check [Amazon’s device list](https://developer.amazon.com/docs/device-specs/ft-identify-tablet-devices) if unsure.

## Connect from Windows

Use Git Bash, Python 3.11 or newer, [uv](https://docs.astral.sh/uv/), and [Google's SDK Platform Tools](https://developer.android.com/tools/releases/platform-tools). Extract the ZIP outside this checkout. Adjust the path below to your copy. The tool uses the default local ADB server on port 5037 and expects one USB Android device.

1. Charge the tablet and connect directly using a known data-capable micro-USB cable. Disconnect other Android devices.
2. Enable ADB in the Fire's device or developer settings. Unlock the screen. Follow [Amazon's driver instructions](https://developer.amazon.com/docs/fire-tablets/connecting-adb-to-device) if Windows detects the Fire but cannot load the Android interface.
3. Run the commands below. Approve USB debugging on your own computer. Keep the serial number printed by ADB private.

```bash
export PYTHONUTF8=1
export PATH="$HOME/Downloads/platform-tools:$PATH"
adb devices -l
uv run --no-project python -X utf8 thor.py probe
```

Repeated AutoPlay windows can indicate USB disconnects. A charging light alone tells you very little about the data connection. Try a different cable and port, then repeat the minute-long probe. Any disconnect during a copy can leave an incomplete export.

## Read offline with KOReader

On the Wi-Fi Thor, **KOReader v2026.07.1 for 32-bit ARM** installed and displayed a local EPUB with Wi-Fi disabled. This does not restore Amazon store access or unlock protected purchases. Back up anything important using the next section before making changes. Free space is required for both installation and unpacking.

Use the [official release](https://github.com/koreader/koreader/releases/tag/v2026.07.1). The SHA-256 below is specific to the ARM build of this version. These Git Bash commands stop on errors, create a temporary directory outside the checkout and avoid replacing an installed app or existing guide.

```bash
(
  set -eu
  uv run --no-project python -X utf8 thor.py probe
  tmp=$(mktemp -d)
  apk="$tmp/koreader.apk"
  curl -fL https://github.com/koreader/koreader/releases/download/v2026.07.1/koreader-android-arm-v2026.07.1.apk -o "$apk"
  echo "37c5b72202241ee8e85d186b9147534ffde28d39a98981e3e8f794274ee7df93  $apk" | sha256sum -c -
  adb -d install --no-streaming "$(cygpath -w "$apk")"
  uv run --no-project python -X utf8 guide.py "$(cygpath -w "$tmp/Start-here.epub")"
  # Git Bash otherwise rewrites Android paths as Windows paths.
  export MSYS_NO_PATHCONV=1
  adb -d shell 'mkdir /sdcard/Reading'
  adb -d push "$(cygpath -w "$tmp/Start-here.epub")" /sdcard/Reading/Start-here.epub
  adb -d shell 'am start -W -a android.intent.action.VIEW -d file:///sdcard/Reading/Start-here.epub -t application/epub+zip -n org.koreader.launcher/.MainActivity'
)
```

Use a new folder name throughout if Reading already exists. Dismiss the first-run message. Turn Wi-Fi off in Settings and tap the right side to turn a page. Return Wi-Fi to its previous setting. Reopen KOReader from Apps.

For daily use, copy an ordinary EPUB or PDF into **This PC → Fire → Internal storage → Reading** in Windows Explorer. In KOReader tap the top edge, open the file browser and choose Reading. The Fire's built-in library may not list these files. If USB is unstable, fix the connection before relying on it for transfers. Fire OS 4 is old, so keep sensitive accounts off it.

## Send from calibre over USB

Open the Reading folder in KOReader's file browser. Tap **+ → Set as HOME folder → Set as HOME**. The title changes to **☆ Home**. This sets a shortcut and leaves other folders accessible.

If Windows cannot see the folder after you created it through ADB, ask Android to index the guide. Do this before opening calibre.

```bash
MSYS_NO_PATHCONV=1 adb -d shell am broadcast -a android.intent.action.MEDIA_SCANNER_SCAN_FILE -d file:///sdcard/Reading/Start-here.epub
```

1. Open [calibre for Windows](https://calibre-ebook.com/download_windows). Allow it to manage the Fire and wait for **Jobs: 0**.
2. Choose **Device → Configure this device**. Check **epub** in the format list and leave PDF enabled. Set the destination folders field to just `Reading` and keep the filename template as it is.
3. Restart calibre and wait for **Connected Fire**. Drag a DRM-free EPUB into the library, select it, then click **Send to device**. Wait for **Jobs: 0**.
4. Open Home in KOReader. If the list was already open, tap the house icon to refresh. A green check in calibre only confirms a copy exists somewhere on the device. Check the actual folder after your first transfer. If calibre cannot see the destination it can fall back to Books.

## Copy the files first

Choose a fresh private destination with room for the whole tablet. Shared storage includes hidden folders and caches. Sparse files can take more space on the PC than the Fire reports. Backups may contain private messages, tokens and personal files. Keep them out of Git and cloud sync.

```bash
dest="$HOME/Fire HDX Backups/$(date +%Y%m%d-%H%M%S)"
uv run --no-project python -X utf8 thor.py files "$dest"
uv run --no-project python -X utf8 thor.py verify "$dest"
```

- Open **Reading files.html** beside **Shared** for a local index. Copy ordinary books, photos, music and documents to another reader or back to the tablet. Some files still require the original account, reader or license.
- **Apps** holds user APK installers. Reinstallation depends on architecture, signatures, Android version and licensing. An APK alone doesn't include progress or sign-ins.
- **Metadata/inventory.json** maps original paths to Windows-safe names. **SHA256SUMS.txt** records digests of the incoming bytes. Verification rereads the local copies and checks sizes against the initial listing. It cannot detect inaccessible folders or changes before transfer.
- If a copy fails, keep the partial folder separate and retry in a new destination. The tool refuses to overwrite a backup. A live Android filesystem can change during a copy.

Open **Files worth checking.html** for a selection of personal-file candidates grouped by content digest. This compares copies inside the export only. Run `uv run --no-project python -X utf8 thor.py review "$dest"` to rebuild it.

## Optional private app data

Unlock the Fire first. Request eligible user-app data separately. The example excludes an app whose backup agent stalled during testing. Omit the option if the app is absent. Repeat `--exclude` for other installed packages as needed.

```bash
uv run --no-project python -X utf8 thor.py data "$dest/AppData.ab" --exclude com.zappos.android
uv run --no-project python -X utf8 thor.py check "$dest/AppData.ab"
```

Tap **Back up my data** within about a minute. If both buttons are disabled, check whether a backup is already running. An expired dialog can linger after timeout. Dismiss it with Back before retrying. Use a fresh filename for each attempt.

The data command saves a separate .ab.sha256 checksum. A blank optional password leaves the archive unencrypted. Save any encryption password privately. The checker understands unencrypted KitKat archives only. Encrypted archives are saved but cannot be validated by this tool. It checks the compressed stream and counts packages with nonempty payloads without extracting them. An app may opt out or omit settings. A successful check cannot guarantee a successful restore.

An Android backup may permit a selective recovery workflow on compatible legacy hardware with matching apps and signatures. A restore can overwrite existing app data. Keep the original archive and test on a spare device first. These files cannot roll back a ROM, recover a failed flash, or recreate DRM authorizations.

## Why a separate KitKat client?

A modern ADB client sent all the quoted backup switches as one package name on the test Fire. The tablet immediately reported success and wrote a 41-byte archive with zero apps. KitKat's [backup service](https://android.googlesource.com/platform/system/core/+/android-4.4.4_r1/adb/backup_service.c) splits arguments on colons. This tool passes package names in that format through the local ADB server and keeps the ordinary on-device confirmation.

If an archive stops growing, check the backup service locally. These logs can expose app names. Avoid posting raw logs.

```bash
adb -d shell logcat -d -s BackupManagerService:V | tail -30
```

Large apps can take several minutes. After a failed request, wait for Android to finish. If the service stays stuck, save other work before restarting the tablet. Exclude the stalled package on the next attempt. Disable USB debugging when finished if you no longer need it.

## Test without a tablet

```bash
PYTHONUTF8=1 uv run --no-project python -X utf8 -m unittest -v
```

## If Fire OS stops working

See [A fallback OS for Thor](fallback-os.md) for replacement candidates, the limits of dual boot, and recovery checks before a wipe.
