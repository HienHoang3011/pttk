import io
import json
import unittest
import urllib.error
from unittest.mock import patch

from domain.errors import ServiceUnavailable
from infrastructure.AnswerComposer import AnswerComposer


def failure(code):
    return urllib.error.HTTPError("http://test", code, "x", {}, io.BytesIO())


def success():
    answer = {"status": "Answered", "answer": "No.", "citations": [1]}
    return io.BytesIO(json.dumps({"candidates": [{"content": {"parts": [{"text": json.dumps(answer)}]}}]}).encode())


@patch("infrastructure.AnswerComposer.time.sleep")
@patch("infrastructure.AnswerComposer.urllib.request.urlopen")
class ComposerTest(unittest.TestCase):

    def testAnOverloadedProviderIsTriedAgain(self, urlopen, _):
        urlopen.side_effect = [failure(503), success()]
        self.assertEqual(AnswerComposer("key").compose("Safe?", "Plant", ["Toxic."]), ("Answered", "No.", [0]))

    def testARefusedKeyIsNotTriedAgain(self, urlopen, _):
        urlopen.side_effect = [failure(403), success()]
        with self.assertRaises(ServiceUnavailable):
            AnswerComposer("key").compose("Safe?", "Plant", ["Toxic."])
        self.assertEqual(urlopen.call_count, 1)
