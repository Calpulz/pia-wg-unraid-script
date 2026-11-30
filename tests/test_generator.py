import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import requests
from piawg import piawg


class GeneratorTests(unittest.TestCase):
    def test_server_retry_preserves_verification_and_uses_response_port(self):
        client = piawg.__new__(piawg)
        client.region = 'Netherlands'
        client.server_list = {'Netherlands': {'servers': {'wg': [
            {'ip': '192.0.2.1', 'cn': 'first'},
            {'ip': '192.0.2.2', 'cn': 'second'},
        ]}}}
        client.token, client.publickey = 'token', 'public'
        session = Mock()
        response = Mock()
        response.json.return_value = {'status': 'OK', 'server_port': 4567}
        session.get.side_effect = [requests.ConnectionError('unavailable'), response]
        with patch('piawg.requests.Session', return_value=session):
            ok, _ = client.addkey()
        self.assertTrue(ok)
        self.assertEqual(client.connection['server_ip'], '192.0.2.2')
        self.assertEqual(client.connection['server_port'], 4567)
        self.assertTrue(session.verify.endswith('ca.rsa.4096.crt'))
        self.assertEqual(session.get.call_count, 2)

    def test_outputs_use_returned_port_and_existing_public_key(self):
        spec = importlib.util.spec_from_file_location('generator', Path(__file__).resolve().parents[1] / 'generate-config.py')
        generator = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(generator)
        client = Mock()
        client.server_list = {'Netherlands': {'servers': {'wg': [{}]}}}
        client.privatekey, client.publickey = 'private', 'public'
        client.get_token.return_value = True
        client.addkey.return_value = (True, None)
        client.connection = {'peer_ip': '10.2.3.4', 'dns_servers': ['10.0.0.1'],
                             'server_key': 'server-key', 'server_ip': '192.0.2.2', 'server_port': 4567}
        with tempfile.TemporaryDirectory() as directory:
            args = ['generate-config.py', '--region', 'Netherlands', '--username', 'u',
                    '--password', 'p', '--config', 'wg1', '--config-dir', directory]
            with patch.object(generator, 'piawg', return_value=client), patch.object(sys, 'argv', args):
                generator.main()
            config = (Path(directory) / 'wg1.conf').read_text()
            metadata = (Path(directory) / 'wg1.cfg').read_text()
        self.assertIn('Endpoint = 192.0.2.2:4567', config)
        self.assertIn('PublicKey:0="public"', metadata)


if __name__ == '__main__':
    unittest.main()
