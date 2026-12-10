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
        self.assertNotIn('DNS =', config)
        self.assertIn('Table=off', config)
        self.assertIn('PostUp=ip -4 route replace default dev wg1 table 201', config)
        self.assertIn('PostDown=ip -4 route replace unreachable default table 201', config)
        self.assertEqual(config.count('#PIA'), 2)

    def test_invalid_tunnel_names_are_rejected_before_key_generation(self):
        spec = importlib.util.spec_from_file_location('generator_invalid', Path(__file__).resolve().parents[1] / 'generate-config.py')
        generator = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(generator)
        for name in ('wg01', 'wg56', '../wg1', 'wg1;echo'):
            client = Mock()
            client.server_list = {'Netherlands': {'servers': {'wg': [{}]}}}
            args = ['generate-config.py', '--region', 'Netherlands', '--username', 'u',
                    '--password', 'p', '--config', name]
            with self.subTest(name=name), patch.object(generator, 'piawg', return_value=client), patch.object(sys, 'argv', args):
                with self.assertRaises(SystemExit):
                    generator.main()
            client.generate_keys.assert_not_called()

    def test_active_unraid_interface_is_not_overwritten(self):
        spec = importlib.util.spec_from_file_location('generator_active', Path(__file__).resolve().parents[1] / 'generate-config.py')
        generator = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(generator)
        client = Mock()
        client.server_list = {'Netherlands': {'servers': {'wg': [{}]}}}
        args = ['generate-config.py', '--region', 'Netherlands', '--username', 'u',
                '--password', 'p', '--config', 'wg1', '--config-dir', '/etc/wireguard']
        with patch.object(generator, 'piawg', return_value=client), patch.object(sys, 'argv', args), \
                patch.object(generator.os.path, 'realpath', return_value='/etc/wireguard'), \
                patch.object(generator.subprocess, 'run', return_value=Mock(stdout='wg0 wg1')):
            with self.assertRaises(SystemExit):
                generator.main()
        client.generate_keys.assert_not_called()


if __name__ == '__main__':
    unittest.main()
