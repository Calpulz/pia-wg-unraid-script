#!/usr/bin/env python

from piawg import piawg
import argparse, os, re, subprocess, sys

def main():
    pia = piawg()
    regions = sorted([x for x in pia.server_list if 'wg' in pia.server_list[x]['servers']])

    # Parse arguments
    parser = argparse.ArgumentParser(description='Generate PIA wireguard config')
    parser.add_argument('-r', '--region', dest='region', choices=regions, required=True, help='Select a region', metavar='REGION')
    parser.add_argument('-f', '--config', help='Name of the generated config file (without extension)', required=True)
    parser.add_argument('--username', required=True, help='PIA username')
    parser.add_argument('--password', required=True, help='PIA password')
    parser.add_argument('--config-dir', default='.', help='Directory to save the generated config file (default: current directory)')
    args = parser.parse_args()

    # Unraid derives the policy-routing table from the wg interface number.
    match = re.fullmatch(r'wg(0|[1-9]\d*)', args.config)
    if not match or int(match.group(1)) > 55:
        parser.error('--config must be an Unraid interface name from wg0 to wg55')
    route_table = 200 + int(match.group(1))
    config_dir = os.path.abspath(args.config_dir)
    if os.path.realpath(config_dir) in ('/etc/wireguard', '/boot/config/wireguard'):
        active = subprocess.run(['wg', 'show', 'interfaces'], capture_output=True, text=True, check=True)
        if args.config in active.stdout.split():
            parser.error(f'{args.config} is active; stop it before generating a replacement')

    # Select region
    region = args.region
    print("Selected region: '{}'".format(region))
    pia.set_region(region)

    # Generate public and private key pair
    pia.generate_keys()

    # Get credentials from arguments
    username = args.username
    password = args.password

    # Get token
    if not pia.get_token(username, password):
        print("Error logging in with provided credentials.")
        sys.exit(1)
    print("Login successful!")

    # Add key
    status, response = pia.addkey()
    if status:
        print("Added key to server!")
    else:
        print("Error adding key to server")
        print(response)
        sys.exit(1)

    # Build config
    config_name = args.config
    # Validate all required data before opening either output file.
    for field in ('peer_ip', 'server_key', 'server_ip', 'server_port'):
        if not pia.connection.get(field):
            raise ValueError(f'PIA response is missing {field}')
    config_file = f"{config_name}.conf"

    # Ensure the config directory exists
    if not os.path.exists(config_dir):
        os.makedirs(config_dir)

    # Combine the config directory and config file name
    config_path = os.path.join(config_dir, config_file)

    # Add the comments under [Interface] and [Peer]
    with open(config_path, 'w') as config_file:
        os.chmod(config_path, 0o600)
        config_file.write("[Interface]\n")
        config_file.write("#PIA\n")
        config_file.write(f"PrivateKey = {pia.privatekey}\n")
        config_file.write(f"Address = {pia.connection['peer_ip']}\n")
        # Unraid does not ship resolvconf, which wg-quick invokes for DNS=.
        # Docker DNS is configured separately; do not change host DNS/routes.
        config_file.write("Table=off\n")
        config_file.write(f"PostUp=ip -4 route replace default dev {config_name} table {route_table}\n")
        config_file.write(f"PostDown=ip -4 route replace unreachable default table {route_table}\n\n")
        config_file.write("[Peer]\n")
        config_file.write("#PIA\n")
        config_file.write(f"PublicKey = {pia.connection['server_key']}\n")
        config_file.write(f"Endpoint = {pia.connection['server_ip']}:{pia.connection['server_port']}\n")
        config_file.write("AllowedIPs = 0.0.0.0/0\n")
        config_file.write("PersistentKeepalive = 25\n")

    print(f"Wireguard configuration saved to {config_path}")

    # Generate the public key for the .cfg file from the private key
    public_key_cfg = pia.publickey

    # Generate the .cfg file with the same name as the config
    cfg_file_path = os.path.join(config_dir, f"{config_name}.cfg")
    network = pia.connection['peer_ip'].rsplit('.', 1)[0] + ".0/24"  # Adjust the network to match "10.26.147.0/24"

    cfg_content = f"""
PublicKey:0="{public_key_cfg}"
PROT:0=""
Network:0="{network}"
Endpoint:0=""
UPNP:0="no"
DROP:0=""
RULE:0=""
TYPE:1="8"
Address:1=""
"""

    # Save the .cfg file
    with open(cfg_file_path, 'w') as cfg_file:
        os.chmod(cfg_file_path, 0o600)
        cfg_file.write(cfg_content.strip())

    print(f"Unraid configuration saved to {cfg_file_path}")

if __name__ == '__main__':
    main()
