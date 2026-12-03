# Validation record

Validated on 3 December 2026 against Omarchy **4.5.0-3**, Hyprland **0.56.2**.

## Assets and configuration

`python3 tools/validate-assets.py` passed:

* 32 unique movie-frame JPEG hashes, eight frames per environment.
* All original JPEGs decode and match the wallpaper files byte-for-byte.
* Resolutions match catalog records: 20 at 2560×1440, 11 at 1920×1080,
  and one supplied IMAX still at 1024×745. None is mislabeled as 4K.
* Theme TOML parses, appearance Lua compiles, Bash launchers parse.
* All generated Xcursor chunks, hotspots, dimensions and file bounds validate.

## Isolated integration tests

`python3 -m unittest discover -s tests -v`: **6 tests passed**. Each test uses
a temporary HOME and stub external desktop commands. Covered:

* Installation, collision refusal and preservation of unrelated files.
* All four theme switches and synchronous native-hook deadlock avoidance.
* Manual and random selection, no immediate random repeat, collection isolation.
* Independent rotation settings, allowed interval validation, timer start/stop.
* Automatic rotation stop when a non-Interstellar native theme is selected.
* Native-switch failure rollback, backup, restoration, optional exact config
  restoration, optional GTK import removal, uninstallation.
* Real loopback HTTP requests: session authorization, host/origin validation,
  traversal rejection, input rejection, and gallery actions invoking the CLI.

These isolate the suite's behavior; they are not proof that every third-party
application behaves identically on every Omarchy release.

## Browser checks

The real local gallery was opened in an isolated headless Chromium profile.
**17 assertions passed**, including all four filters, eight frames per filter,
32-frame browsing, full preview open/close, and no horizontal page overflow at
1440px desktop and 390px mobile widths. No JavaScript exceptions were reported.
See [the machine-readable record](gallery-validation.json). The gallery
screenshots are actual browser captures, not visual mockups.

## Live desktop checks

The suite was installed in this user's Omarchy installation after its recovery
point was saved. All four environments appeared in the native theme list and
were activated with the real Omarchy theme command. Each passed:

* `hyprctl reload` followed by empty `hyprctl configerrors`.
* Native theme-name and matching wallpaper-collection checks.
* Expected compositor rounding: 16 / 3 / 14 / 6.
* A responsive native shell (`omarchy-shell shell ping` returned `ok`).

The actual systemd user timer started at 900 seconds; manually activating its
real oneshot service selected a different Tesseract wallpaper, and disabling
rotation stopped the timer. This tests the timer registration, service and
rotation action; it does **not** claim that every full 15-minute-to-24-hour
wall-clock interval was allowed to elapse. See [live results](live-validation.json).

Native theme restoration and background restoration were exercised after live
checks. Full uninstall/config restoration is covered by isolated lifecycle
tests, not by deleting the installed user's suite during normal use.

Only the isolated gallery screenshots are published. Live desktop screenshot
attempts were withheld: application surfaces remained visible even when the
workspace API reported an empty workspace. This does not affect the compositor
and rotation checks above. The desktop checker records its findings without
publishing captures of the user's applications.

## Deliberately unclaimed

* Native lock authentication/password/fingerprint flows were not exercised.
  The existing authentication plugin is unchanged; theme palette fields and
  wallpaper are supplied through Omarchy's own mechanism.
* Optional legacy Waybar/Mako/Walker/Hyprlock files were not launched as a
  replacement desktop stack.
* Cursor binaries passed structural validation; optional cursor activation and
  every application's cursor alias rendering were not tested live.
* The optional GTK overlay's import lifecycle was tested in isolation. Existing
  real GTK CSS was preserved; the overlay was not enabled in this installation.
* No verified license to redistribute the film frames was found. They retain
  studio copyright; the repository is private and records their sources.
