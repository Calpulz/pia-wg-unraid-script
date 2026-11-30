import requests
import json
from requests_toolbelt.adapters import host_header_ssl
import urllib3
import subprocess
from pathlib import Path

# PIA uses the CN attribute for certificates they issue themselves.
# This will be deprecated by urllib3 at some point in the future, and generates a warning (that we ignore).
urllib3.disable_warnings(urllib3.exceptions.SubjectAltNameWarning)


class piawg:
    def __init__(self):
        self.server_list = {}
        self.get_server_list()
        self.region = None
        self.token = None
        self.publickey = None
        self.privatekey = None
        self.connection = None

    def get_server_list(self):
        r = requests.get('https://serverlist.piaservers.net/vpninfo/servers/v6', timeout=30)
        r.raise_for_status()
        # Only process first line of response, there's some base64 data at the end we're ignoring
        data = json.loads(r.text.splitlines()[0])
        for server in data['regions']:
            self.server_list[server['name']] = server

    def set_region(self, region_name):
        self.region = region_name

    def get_token(self, username, password):
        # Use PIA's central token API; regional metadata servers may no longer
        # present certificates issued by PIA's WireGuard CA.
        r = requests.post(
            'https://www.privateinternetaccess.com/api/client/v2/token',
            files={'username': (None, username), 'password': (None, password)},
            timeout=30,
        )
        r.raise_for_status()
        token = r.json().get('token')
        if not token:
            return False
        self.token = token
        return True

    def generate_keys(self):
        self.privatekey = subprocess.run(['wg', 'genkey'], stdout=subprocess.PIPE, encoding="utf-8", check=True).stdout.strip()
        self.publickey = subprocess.run(['wg', 'pubkey'], input=self.privatekey, stdout=subprocess.PIPE,
                                        encoding="utf-8", check=True).stdout.strip()

    def addkey(self):
        s = requests.Session()
        s.mount('https://', host_header_ssl.HostHeaderSSLAdapter())
        s.verify = str(Path(__file__).resolve().parent / 'ca.rsa.4096.crt')

        for server in self.server_list[self.region]['servers']['wg']:
            try:
                r = s.get(
                    'https://{}:1337/addKey'.format(server['ip']),
                    params={'pt': self.token, 'pubkey': self.publickey},
                    headers={'Host': server['cn']}, timeout=15,
                )
                r.raise_for_status()
                data = r.json()
                if data.get('status') == 'OK':
                    data['server_ip'] = server['ip']
                    self.connection = data
                    return True, None
            except (requests.RequestException, ValueError):
                # Do not log exceptions: request URLs can contain the token.
                continue
        return False, 'No WireGuard server in the selected region accepted the key.'
