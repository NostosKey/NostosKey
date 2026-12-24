# NostosKey 0.5.0-alpha.11

## Paired client gateway

The optional [client profile](CLIENTS.md) runs alongside the standard cookie-protected Studio gateway. It requires a device certificate and personal vault authentication. It provides a limited read and sign-in API. Device trust is independent of workspace membership. The default installation opens no client port.

## Compatibility results

The pinned Bitwarden OSS Chrome 2026.11.2 extension signed in and synced synthetic V1 and V2 accounts through the client gateway in Chromium. Ctrl+Shift+L filled the saved username and password on a matching test site and left an unrelated origin empty. Touch-emulated mobile web unlock and item display passed at 360 and 390 CSS pixels for both formats. A separate Compose check reached the paired API through host loopback and denied anonymous access. The browser web checks use a synthetic workspace authorization responder. Native mobile apps, physical phones, production TLS enrollment, extension writes and automatic device revocation are outside this trial.

## Verified resume and MFA

For synthetic PBKDF2 vaults, **Copy from V1** accepts a current source authenticator code. Enroll the destination separately. After an interruption choose **Resume interrupted copy** and authenticate again. Only matching items are reused. The browser compares decrypted content, folder membership, custom fields and history before creating missing records. Any unexpected content blocks resume.

The isolated test enrolled TOTP, rejected missing MFA and lost the response to item 113 after the server committed it. A new browser session resumed and verified 888 items and 11 folders. The source items and folders remained unchanged. This is a create-only copy, not an atomic transaction. Keep backups. Duplicate folder names, concurrent edits and unsupported records can prevent recovery.

## Agent Bridge

Separate, expiring MCP launch grants scope synthetic planning and migration evidence. The new inject-dev grant permits one fixed local development probe. The generated synthetic credential travels by pipe to an isolated Python process. No secret or subprocess output is returned to the model. The bridge cannot access personal vaults.

Synthetic testing only. No live conversion, automatic retries or production credential injection. See the Studio and Agent Bridge guides in this release.
