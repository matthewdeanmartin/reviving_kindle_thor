# A fallback OS for the 2013 Fire HDX 7

**Keep working Fire OS while KOReader can open local books.** If the Amazon store stops working, USB and local EPUB reading are already independent of that service. Consider an OS replacement if the launcher blocks local use, a factory reset strands the device at registration, or a required reader no longer runs on API 19. Check for a failing battery, a worn USB port or exhausted storage before blaming the OS.

This is a feasibility assessment. No installation or recovery was tested. The normal backup in this project saves content and some app data. It cannot put Fire OS back.

## Can it have two systems?

A second system alongside Fire OS would require a proven boot selector and an isolated place for its system and user data. I found no validated dual-boot procedure for this particular Thor build. The two Android storage labels sdcard0 and sdcard1 do not establish that two bootable slots exist. Do not partition them based on those names.

The practical research path is **one replacement system at a time**, with a separate documented way back to stock. A second, inexpensive Thor is the best test bench if preserving the original installation matters. Another option is to keep a PC copy of the library and move the EPUBs to a different reader while investigating.

## Identify the hardware first

[Amazon’s model table](https://developer.amazon.com/docs/device-specs/ft-identify-tablet-devices) distinguishes the 2013 HDX 7 (KFTHWI or KFTHWA) from the HD 7, HDX 8.9 and later Fires. Only the Wi-Fi KFTHWI was examined here. A matching codename alone is insufficient. Record these read-only values privately before considering any change.

```bash
adb -d shell getprop ro.product.model
adb -d shell getprop ro.product.device
adb -d shell getprop ro.build.fingerprint
adb -d shell getprop ro.build.version.name
adb -d shell getprop ro.bootloader
adb -d shell df /data
```

The test device displayed Fire OS 4.5.5.4 in Settings. Android reported 4.5.5.3, build 455007020, Android 4.4.3, device thor. Treat that mismatch as unresolved. A bootloader property of THOR says nothing about whether it is unlocked. ADB authorization only establishes debugging access.

## Candidates to investigate

| Candidate | Evidence | What still needs proof |
|---|---|---|
| LineageOS 14.1, Android 7.1 | [Thor board configuration](https://github.com/LineageOS/android_device_amazon_thor/blob/cm-14.1/BoardConfig.mk) and a [2022 unofficial Thor build listing](https://androidfilehost.com/?fid=17825722713688280055) | Obtainable, authentic image, installation prerequisites for this build and usable recovery |
| LineageOS 16, Android 9 | [Historical unofficial Thor releases](https://androidfilehost.com/?flid=147350&w=files) include a 2021 build | Same checks plus evidence that sleep, touch, graphics and USB work reliably |

Start by evaluating 14.1 because there is a device-specific source trail. A newer Android number alone does not establish reliability. These listings do not demonstrate live downloads, ongoing maintenance, or trustworthy provenance. Neither candidate should be assumed safe for sensitive accounts. Do not use a modern ROM for an unrelated device also called Thor.

## Decision before any wipe

1. Find a maintained, model-specific procedure that explicitly handles the observed firmware, boot state and recovery environment. Record prerequisites, known failures, and a stop point before each destructive operation. If no supported path exists, stop here.
2. Establish a trusted source for every required file and verify published signatures or independently authenticated digests. A matching MD5 on a file host alone does not establish authenticity.
3. Identify the exact stock recovery image and prove the recovery route remains accessible if Android fails to start. Preserve device-specific information privately. Rehearse rollback on a spare before risking a working reader.
4. Verify the private backups, open sample files on a PC, confirm stable power and USB, and check storage requirements for both installation and rollback. Never proceed while AutoPlay cycles. A clean one-minute probe is only a first check.
5. Get explicit approval for losing local app state and possibly Amazon registration. Keep the only backup off the device. Avoid changing firmware if offline reading is the only goal.

## Acceptance test for a spare

Boot without signing into a service. Check touch at all four corners, rotation, brightness, Wi-Fi reconnection, charging, USB file transfer, sleep overnight and wake. Restart twice. Install a compatible reader, open the sample EPUB offline, change font size and confirm progress survives another reboot. Send a second book via calibre. Finally restore stock on the spare and repeat the USB check. Record build identifiers and failures without personal data.

Until those tests pass, treat a replacement OS as an experiment. The [working KOReader setup](README.md#read-offline-with-koreader) remains the fallback for everyday reading.
