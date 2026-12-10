# pia-wg
A WireGuard configuration utility for Private Internet Access

This is a Python utility that generates WireGuard configuration files for the Private Internet Access VPN service. This allows you to take advantage of the WireGuard protocol without relying on PIA's proprietary client.

This was created by reverse engineering the [manual-connections](https://github.com/pia-foss/manual-connections) script released by PIA. At this stage, the tool is a quick and dirty attempt to get things working. It could break at any moment if PIA makes changes to their API.

## UNRAID USERSCRIPT

This has been modified to work with UNRAID OS though the UserScripts Plugin. Wireguard Config file (wg.conf) and UNRAID config file (wg.cfg) are both generated and placed inside the wireguard directory.

**This was mainly done for my own use. It may break or not function with different setups.**

## REQUIREMENTS

- Unraid OS and the User Scripts plugin.
- `git`, `python3` with virtual environment support, `pip`, and the `wg` command. Depending on your Unraid installation, additional packages or a package plugin may be needed.

## INSTRUCTIONS
- In the UNRAID WebGUI, go to Settings>UserScripts>ADD NEW SCRIPT
- Name the Script. Example: "PIA Config Generator"
- Click the small cog by this new script and click "EDIT SCRIPT"
- Copy and paste the script below
```bash
#!/bin/bash
set -euo pipefail
umask 077

workdir="$(mktemp -d /tmp/pia-wg-unraid.XXXXXX)"
trap 'rm -rf -- "$workdir"' EXIT

git clone https://github.com/Calpulz/pia-wg-unraid-script.git "$workdir/repo"
cd "$workdir/repo"

python3 -m venv venv
source venv/bin/activate
python -m pip install -r requirements.txt

python generate-config.py --region "REGION" --username "USERNAME" --password "PASSWORD" --config "CONFIGNAME" --config-dir "/etc/wireguard"
```
- The script clones a fresh copy into a temporary directory, stops if a command fails, and cleans up its temporary files on exit.
- Stop the target tunnel first. The generator refuses to overwrite an active tunnel in Unraid's WireGuard directory. Back up the existing configuration before regenerating it.
- After the script has run, 2 config files will have been generated in the output directory. For Example, wg1.conf and wg1.cfg.
- **NEXT IS IMPORTANT**
- In the UNRAID WebGUI go to Settings>VPN Manager
- You should now see the new tunnel with "PIA" as its local and peer names. Click "APPLY" before activating it so Unraid can create the Docker network and its routing rules.
- **UNRAID OS will then add extra configuration to the config files that were generated that is needed for the tunnel to function!**
- Now you can enable the tunnel.
- Simply change any dockers to use this new network for them to use the PIA VPN.
- Configure DNS for each Docker container and verify both its public IP and DNS using the [Unraid VPN guide](https://docs.unraid.net/unraid-os/system-administration/secure-your-server/secure-your-outgoing-comms/). The generator does not set host DNS: Unraid may not have the `resolvconf` program required by `wg-quick` for a `DNS` line.

Credentials in User Scripts and command-line arguments can be visible to users with sufficient access to the server. Restrict access to the script. The script overwrites files with the chosen name; back them up before regenerating an existing tunnel. It creates a new key and does not activate or verify the tunnel.

The generated config uses `Table=off` to avoid changing the host's default route. Its hooks update Unraid's Docker routing table for the chosen interface (for example, table 201 for `wg1`) when the tunnel starts and stops. Check the settings after applying them in VPN Manager, as Unraid versions may rewrite the config. A successful login and key registration do not prove that the VPN server completed a WireGuard handshake: verify the handshake and container traffic after activation. Test leak protection separately; these hooks alone do not guarantee a kill switch for every failure mode.

Regions are fetched from PIA at runtime, so names and availability can change. This generator does not configure port forwarding or IPv6 routing. A PIA account and a live connection are required to verify a generated tunnel.

The generated Unraid metadata currently assumes the assigned IPv4 address belongs to a /24 network. Verify the settings in VPN Manager after generation, particularly if PIA changes its addressing.

## RouterOS

`configure-ros.py` is a legacy upstream utility and is not part of the Unraid workflow. To use it, install `requirements-routeros.txt` separately. Its current compatibility with RouterOS has not been verified.

## Configuration
All configuration is done inside the UNRAID UserScript by editing the following line:
```
python generate-config.py --region "REGION" --username "USERNAME" --password "PASSWORD" --config "CONFIGNAME" --config-dir "/etc/wireguard"
```


```
Arguments:
  --region "REGION"          Region name from PIA's current server list
  --username "USERNAME"      PIA account username
  --password "PASSWORD"      PIA account password
  --config "CONFIGNAME"      Unraid interface name, e.g. wg1 (wg0 through wg55)
  --config-dir "DIRECTORY"   Output directory (default: current directory)
```
## Example
```
python generate-config.py --region "Norway" --username "a123456" --password "astrongpassword" --config "wg0" --config-dir "/etc/wireguard"
```
