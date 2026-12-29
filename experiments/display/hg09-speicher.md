# HG09 · Storage probe in the iPhone WebView

[Deutsch](hg09-speicher.de.md)

The test looks for a meaningless marker in the same WebView. It stores no device identifiers, credentials or keys and sends no measurements back. Read the results on the iPhone.

## Background

The [Touch Portal tutorial](https://www.touch-portal.com/blog/post/tutorials/create-your-first-webview.php) describes the initial address and navigation without guaranteeing a retention period. [Apple](https://developer.apple.com/documentation/webkit/wkwebviewconfiguration/websitedatastore) supports persistent and temporary data stores. The app configuration is unknown. The earlier r003 tablet test reported temporary values. An iPhone test over HTTP is still needed.

| Field | Meaning |
|---|---|
| Lokal | [localStorage](https://developer.mozilla.org/en-US/docs/Web/API/Web_Storage_API) could hold a low-risk association hint. |
| Sitzung | sessionStorage provides a comparison within one window. |
| DB | IndexedDB may hold structured data and later a [CryptoKey object](https://www.w3.org/TR/webcrypto-2/). This test uses text only. |
| Sicher | Browser value of isSecureContext. Expect NEIN for private HTTP. |
| Crypto | Availability of [crypto.subtle](https://developer.mozilla.org/en-US/docs/Web/API/Crypto/subtle). Individual algorithms remain untested. |

[WebKit may remove website data](https://webkit.org/blog/14403/updates-to-storage-policy/). Finding a marker alone cannot prove device binding or permanent availability. Controls remain blocked without a binding. Key testing requires a separate trial with trusted HTTPS and a stable address. Keep private keys out of web storage text fields.

## Offline reproduction

Run `node experiments/display/test_hg09_storage.cjs` from the root. Chrome receives documents through intercepted requests without a network service. Changing to HTTPS or a different port tests separate storage areas. A new tab and an isolated browser context only model browser behavior. Restarting the iOS app requires a separate test.

## Future device test

Coordinate with the user and device owner in advance. Use only the iPhone with the regular installation. Stop if isolation is unclear. Use the existing test page and record its original address for restoration.

1. Prepare a separate [temporary reader](hg09-speicher-leser.md) on one private PC address. Create the [handler](hg09_storage_handler.cjs) once with host, port and a random path consisting of a slash and 32 lowercase hex digits. Pass only `handle` to the reader. Limit the session to 45 minutes. Keep raw logs disabled. Use a separate instance for prechecks because the first successful GET consumes the write phase.
2. Set the address once in the existing WebView. Keep host, port, protocol and path fixed. Perform one action at a time and wait for feedback. The first display must show SETZEN #1. If this is missing or unexpected requests occur, go to cleanup.
3. Tap “Neu laden” and expect LESEN with a higher number. Wait for the final DB display. An unchanged number leaves a fresh request unconfirmed.
4. Leave and reopen the test page manually on the iPhone. Record the number and fields. If the document persists, reload explicitly and record that result separately.
5. With permission, fully close and restart only the iPhone app and reopen the same page. Keep reader and address unchanged. Record the results. A match proves survival through this restart only.
6. Set `remove()` locally and reload. Wait for LÖSCHEN and LEER in previously usable stores. Set `verify()` and reload again. LESEN must confirm LEER. FEHLER, BLOCK, ZEIT or FREMD leave cleanup uncertain. Avoid deleting unrelated data or entire site stores.
7. Restore and verify the original address. Close the reader and check the port, including after cancellation. Premature process loss can leave an empty test marker.

| Observation | Number | Local | Session | DB | Secure | Crypto |
|---|---|---|---|---|---|---|
| Set | | | | | | |
| Reload | | | | | | |
| Reopen | | | | | | |
| App restart | | | | | | |
| Delete | | | | | | |
| Verify | | | | | | |

OK means the expected marker was read. LEER means absent. FREMD means unexpected data. FEHLER, BLOCK and ZEIT leave persistence unknown. Record the request counter, visible display and PC controls separately.
