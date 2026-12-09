"""CT Seller one-time codes use the seller site routes, then a second sign-in."""

from __future__ import annotations

import json
import unittest
from unittest import mock

from watcher_test_support import TempHomeTestCase, make_jwt

import auth  # noqa: E402


def _resp(status: int, body: dict) -> mock.Mock:
    response = mock.Mock()
    response.status_code = status
    response.content = json.dumps(body).encode("utf-8")
    response.text = response.content.decode("utf-8")
    response.json.return_value = body
    return response


class SellerMfaTests(TempHomeTestCase):
    def test_send_uses_the_seller_code_route(self) -> None:
        with mock.patch.object(auth.requests, "post", return_value=_resp(200, {"status": "success"})) as post:
            auth.send_seller_mfa_otp("mfa-token-12345678", "email")
        post.assert_called_once()
        url = post.call_args.args[0]
        self.assertTrue(url.endswith("/user/mfa/otp/send"))
        self.assertIn("sellerapi.ctbids.com", url)
        body = json.loads(post.call_args.kwargs["data"])
        self.assertEqual(body["data"]["otpvia"], "email")
        self.assertEqual(body["data"]["mfatoken"], "mfa-token-12345678")

    def test_verify_finishes_with_a_second_seller_sign_in(self) -> None:
        access = make_jwt(3600)
        calls: list[tuple[str, dict]] = []

        def post(url, **kwargs):
            calls.append((url, json.loads(kwargs["data"])))
            if url.endswith("/user/mfa/verify"):
                return _resp(200, {"status": "success"})
            return _resp(200, {"data": {"accessToken": access, "refreshToken": "ref.tok.en"}})

        with mock.patch.object(auth.requests, "post", side_effect=post):
            saved = auth.verify_seller_mfa(
                "mfa-token-12345678",
                "123456",
                username="seller@example.com",
                password="seller-pass",
            )
        self.assertEqual(saved, access)
        self.assertEqual(auth.load_saved_seller_access_token(), access)
        self.assertTrue(calls[0][0].endswith("/user/mfa/verify"))
        self.assertEqual(calls[0][1]["data"]["token"], "123456")
        self.assertTrue(calls[1][0].endswith("/auth/token"))
        self.assertIn("seller.ctbids.com", calls[1][0])
        self.assertEqual(calls[1][1]["data"]["mfatoken"], "mfa-token-12345678")
        self.assertTrue(calls[1][1]["data"]["trustedbrowser"])

    def test_buyer_send_stays_on_the_buyer_route(self) -> None:
        with mock.patch.object(auth.requests, "post", return_value=_resp(200, {"status": "success"})) as post:
            auth.send_buyer_mfa_otp("mfa-token-12345678", "sms")
        url = post.call_args.args[0]
        self.assertIn("/buyer/user/mfa/otp/send", url)
        body = json.loads(post.call_args.kwargs["data"])
        self.assertEqual(body["data"]["type"], "sms")


if __name__ == "__main__":
    unittest.main()
