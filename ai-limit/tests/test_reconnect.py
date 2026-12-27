import unittest
from unittest.mock import patch
import usage

class RecoveryTests(unittest.TestCase):
    def test_offline_backoff_is_released(self):
        with patch.dict(usage._next_attempt, {'claude':900}, clear=True), patch.dict(usage._last_attempt, {}, clear=True), patch.dict(usage._server_until, {}, clear=True), patch.dict(usage._cooldown_until, {}, clear=True):
            usage.recover_connectivity(['claude'], now=100)
            self.assertTrue(usage.due('claude', now=100))

    def test_reconnect_preserves_rate_limit_and_other_provider(self):
        with patch.dict(usage._next_attempt, {'codex':800}, clear=True), patch.dict(usage._last_attempt, {}, clear=True), patch.dict(usage._server_until, {'claude':500}, clear=True), patch.dict(usage._cooldown_until, {'claude':600}, clear=True):
            usage.recover_connectivity(['claude'], now=100)
            self.assertFalse(usage.due('claude', manual=True, now=599))
            self.assertEqual(usage._next_attempt['claude'],600)
            self.assertEqual(usage._next_attempt['codex'],800)

    def test_reconnect_does_not_burst_requests(self):
        with patch.dict(usage._next_attempt, {}, clear=True), patch.dict(usage._last_attempt, {'codex':99}, clear=True), patch.dict(usage._server_until, {}, clear=True), patch.dict(usage._cooldown_until, {}, clear=True):
            usage.recover_connectivity(['codex'], now=100)
            self.assertFalse(usage.due('codex', now=108))
            self.assertTrue(usage.due('codex', now=109))
