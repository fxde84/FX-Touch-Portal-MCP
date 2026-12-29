# Rotation events and device identity

[Deutsch](README.de.md)

Native navigation and bridge notifications serve different purposes.

| Source | Use |
|---|---|
| `When Device Rotates` | Read `Instance Name` and `Orientation` in the same event. r008 routes navigation to the triggering instance. |
| `Orientation` | `1` means portrait and `2` landscape. Other values are unknown. |
| `OnPressedDeviceId` | Device ID from an r009 button press. Equivalence with the instance name remains unverified. |

The r005 archive [observer](../../../apps/touch-portal-plugin/fxtest/orientation.cjs) expects the action `de.fxde84.fxtest.orientation.observe` with exactly two fields for instance and orientation. Mapping to `phone` and `tablet` is session-specific. Messages expire after three seconds. Reading a message never changes the page.

The isolated test confirms handling of synthetic messages. Delivery from a Windows event to the installed plugin and the device display require separate checks.
