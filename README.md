<img src="logo.png" alt="Broadlink Commands" width="360">

[![Validate](https://github.com/semichcsc-byte/broadlink-commands/actions/workflows/validate.yml/badge.svg)](https://github.com/semichcsc-byte/broadlink-commands/actions/workflows/validate.yml)
[![HACS custom](https://img.shields.io/badge/HACS-custom-41BDF5.svg)](https://hacs.xyz)

Learn IR and RF codes from a Broadlink remote and get a Home Assistant button for
each one. No add-on, no Docker, no external database — the codes live in the
config entry and the buttons are ordinary entities.

## Why this exists

Home Assistant's built-in Broadlink integration can learn codes, but only through
`remote.learn_command` in Developer Tools, and what you get back is a command name
you have to wire up yourself. The Broadlink Manager add-on has a nicer learning UI
but stores codes in its own database, so nothing it captures becomes an entity.

This integration does the learning in Home Assistant's own config flow and creates
a `button` entity per command, grouped under a real device.

## What you need

- Home Assistant 2026.10 or newer
- A Broadlink RM mini, RM pro, RM4 mini or RM4 pro
- The device already on your Wi-Fi, set up once with the Broadlink app
- Device lock disabled by you in the Broadlink app

Devices that cannot learn codes are filtered out of discovery and rejected during
manual setup. Only RM pro and RM4 pro support RF; RM mini and RM4 mini are IR-only.
Both RM mini 3 firmware variants, including `RMMINIB`, are supported.

<!-- ha-marketplace:exclude-start -->
## Install

### With Home Assistant Marketplace (2026.11 or newer)

[![Open Broadlink Commands in the Home Assistant Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=semichcsc-byte&repository=broadlink-commands&category=integration)

Open the repository with the button above, install it, then restart Home
Assistant. The Marketplace replaces HACS starting with Home Assistant 2026.11.
Existing HACS installations migrate automatically; do not install a second copy.

### With HACS (Home Assistant 2026.10)

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=semichcsc-byte&repository=broadlink-commands&category=integration)

That button opens this repository straight in your HACS. Press **Download**, then
restart Home Assistant.

To add it by hand instead:

1. Open **HACS**
2. Top right **⋮** → **Custom repositories**
3. Repository: `https://github.com/semichcsc-byte/broadlink-commands`
4. Type: **Integration** → **Add**
5. Search HACS for *Broadlink Commands*, open it, press **Download**
6. Restart Home Assistant

### Without HACS

Copy the `custom_components/broadlink_commands` folder into your Home Assistant
`config/custom_components/` folder, so you end up with
`config/custom_components/broadlink_commands/manifest.json`. Restart Home
Assistant.

<!-- ha-marketplace:exclude-end -->

## Set up your remote

[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=broadlink_commands)

Or go to **Settings → Devices & services → Add integration** and search for
**Broadlink Commands**.

You get a list of the Broadlink devices found on the network. Pick yours, and that
is the whole setup.

**If the list is empty**, choose **Enter an address manually** and type the
device's IP. Discovery uses a network broadcast, and broadcasts do not cross VLANs
or subnets, so a device on a separate IoT network will never show up in the list
even though it is perfectly reachable. Everything after discovery is ordinary
traffic and routes fine.

## Learn a command

On the integration's page, press **Learn a command**.

**Infrared** — press the button on your remote once, when asked.

**Radio frequency** — available only on RM pro and RM4 pro. The first RF command
asks for the frequency. If it is printed on the remote or in its manual, enter it
and press the button once. Otherwise leave it empty and the device scans for it:
hold the button down until the step finishes, then release it and press it once.
Entering the frequency helps with remotes that only send a short burst, such as
many gas fire remotes, which the scan can miss. Later RF commands on the same
device reuse that frequency, so they are a single press.

Then name the command and choose an area. Tick **Test before saving** to fire the
code and check it does the right thing; nothing is saved until you leave that box
unticked, so try as often as you like.

Each command you save becomes a button entity, grouped under the remote.

## Edit a command

Open the command from the integration's page.

Renaming it or moving it to another area keeps the same entity, so dashboards,
automations and scripts carry on working. Tick **Learn the code again** to
recapture the code and keep everything else.

## Export and import commands

Open the integration's page and press **Configure** on the device.

**Export commands** shows every command on that device as YAML: name, type, area,
RF frequency and the code itself. Copy it as a backup, or to move the commands to
another Broadlink.

**Import commands** takes that YAML, from this device or another one, and adds
each command as a new button. Areas are matched by name. A command with the same
name and code as one already on the device is skipped, so importing twice is safe.

```yaml
commands:
  - name: TV Power
    type: ir
    area: Living room
    code: 26004800...
  - name: Gate
    type: rf
    frequency: 433.92
    code: b2003400...
```

## If something does not work

**Adding the integration fails with "Config flow could not be loaded" (500).**
Update Broadlink Commands in the Marketplace (or HACS on older Home Assistant
versions) and restart Home Assistant. This integration
uses `python-broadlink>=1.0.6`, the library distribution used by Home Assistant
2026.10 and later. Older releases requested `broadlink==0.19.0`, which can conflict
with the built-in integration. An incompatible loaded library now produces an
explicit recovery message and a notice in **Settings → System → Repairs** instead
of attempting discovery or authentication. Follow
[the recovery steps below](#incompatible-broadlink-library). For other errors,
include the full traceback from **Settings → System → Logs** when reporting the
issue.

**The button does nothing, or only half works.** Learn the command again. RF
captures fail silently more often than you would think — the code gets saved, it
just is not quite right. Relearning fixes almost every case of a command that
behaves oddly.

**Nothing gets captured.** Hold the remote closer to the Broadlink, within a metre
or so, and make sure its batteries are good.

**It worked and then stopped.** Check the device still has the same IP. If your
router hands out a new one, go to **Settings → Devices & services → Add
integration → Broadlink Commands** again. Select the same device, or choose
**Enter an address manually** and enter its new IP. Recognising the same MAC
address updates the existing entry's address without removing its commands or
buttons; the flow reports that the device is already configured. There is no
separate device-level reconfiguration screen. A static DHCP lease helps prevent
future address changes.

**The Broadlink app locked it.** The app can lock a device, which blocks anything
else from controlling it. Unlock the device in the Broadlink app, then retry setup,
learning or sending. The integration reports locked devices and never changes the
lock setting. If setup is waiting for an unlock, it retries automatically; you
can also reload the integration after unlocking.

**The frequency looks wrong.** Editing an RF command shows the frequency that was
found. Remotes usually print theirs on the back or inside the battery compartment.
If they disagree, correct it and tick **Learn the code again**. Clearing the field
scans from scratch. This is rarely the problem — try relearning first.

### Incompatible Broadlink library

The old `broadlink` distribution and the new `python-broadlink` distribution both
install a module named `broadlink`. Package metadata can say that the new dependency
is installed while Python still loads old files. Broadlink Commands checks the
actual asynchronous API before using it, logs the loaded module's path, and
blocks setup and sending with recovery instructions if it is incompatible.

1. Make a Home Assistant backup. Update Broadlink Commands and any other custom
   integration that still requires the old `broadlink` distribution; otherwise it
   may be installed again. The built-in Broadlink integration already uses the
   new distribution on Home Assistant 2026.10.
2. Restore the dependency environment using the method for your installation:
   - **Home Assistant OS:** rebuild Core with `ha core rebuild` using the Home
     Assistant CLI. This recreates Core's container while keeping your
     configuration.
   - **Home Assistant Container:** recreate the container from your supported
     Home Assistant image, retaining the existing `/config` volume.
   - **An existing Python virtual environment:** stop Home Assistant and use the
     Python executable from the environment that actually runs Home Assistant.
     Remove the old distribution **before** force-reinstalling the new one:

     ```sh
     python -m pip uninstall broadlink
     python -m pip install --force-reinstall --no-deps "python-broadlink==1.0.6"
     ```

     The version above matches Home Assistant 2026.10. Use Home Assistant's
     required version if a newer release pins a different version. Do not run
     these `pip` commands in the Terminal & SSH app: its Python environment is
     separate from Home Assistant Core.
   - **A cached module under `config/deps`:** if the logged path points there,
     stop Home Assistant and remove only the cached `broadlink` package and its
     matching `broadlink` and `python_broadlink` distribution metadata from that
     dependency cache. Leave configuration and other packages untouched. Home
     Assistant reinstalls missing dependencies when it starts.
3. Restart Home Assistant and retry setup or reload the integration. The repair
   notice clears once compatible code is loaded.

Do not delete the integration's config entry, saved commands, or entities. The
integration deliberately does not uninstall packages or reload shared Python
modules automatically, because the built-in integration may also be using them.

## How it works

- Codes live in the config entry, so they survive restarts and are included in
  Home Assistant backups. There is no database and nothing to back up separately.
- Removing a command removes its button.
- The device is contacted during setup, learning and sending, with a read-only
  lock check before each fresh authentication.
- Device communication uses the asynchronous `python-broadlink` library without
  blocking Home Assistant's event loop. UDP endpoints are closed after each
  operation; RF learning keeps the same authenticated handle between steps.
- Nothing leaves your network. The Broadlink cloud is not used.

## Tests

In a Python 3.14 virtual environment, run:

```sh
pip install -r requirements_test.txt
python -m pytest -q
```

The regression tests run against Home Assistant 2026.10 and mock device
communication; they do not contact or change real devices. They also check that
the configuration flow loads successfully through Home Assistant's HTTP API.

## Licence

Apache-2.0.
