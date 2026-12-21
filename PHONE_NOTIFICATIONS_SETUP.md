# Phone calls and message notifications — current support boundary

SILENT V2's **Connect Phone** button opens its existing QR-based remote dashboard. That supports remote interaction and phone microphone/command flows where enabled. It does **not** by itself grant SILENT V2 access to Android's private call/SMS notification stream.

To see calls and messages on Windows, pair the phone with Microsoft's Phone Link and enable notification permissions on both devices. Windows may mirror the notifications, but this source build does not yet have a verified native notification-listener/Android companion service that can reliably forward every call or SMS into SILENT V2 and read it aloud. The assistant is instructed not to claim it has detected a call/message unless a real authorized bridge supplies the event.

A proper follow-up implementation needs an Android companion app using Android's `NotificationListenerService` (explicit user permission required), a secure authenticated local/network bridge, event allow-lists, and controls to pause/disable message/caller details. Do not enable unattended reading of private notifications without choosing the apps and privacy rules first.
