#!/usr/bin/env python3
import unittest
import urllib.error
import paper_preflight as check

class PreflightTests(unittest.TestCase):
    def test_all_three_official_endpoints_required(self):
        def good(url):
            return {"symbols":[{"symbol":"BTCUSDT"}]} if url.endswith("exchangeInfo") else {"serverTime":123456}
        obj=check.check(request=good)
        self.assertTrue(obj["ready_for_public_market_checks"])
        self.assertTrue(obj["no_orders_or_account_credentials"])
    def test_http451_fails_closed_without_cross_exchange_fallback(self):
        def blocked(url):
            if "/fapi/" in url:
                raise urllib.error.HTTPError(url,451,"region blocked",{},None)
            return {"serverTime":123}
        obj=check.check(request=blocked)
        self.assertFalse(obj["ready_for_public_market_checks"])
        self.assertEqual(obj["checks"]["binance_usdm_public"]["reason"],"HTTP_451")
        self.assertEqual(set(obj["checks"]),set(check.ENDPOINTS))
    def test_bad_exchange_info_refuses_readiness(self):
        def bad(url):
            return {"symbols":[]} if url.endswith("exchangeInfo") else {"serverTime":123}
        self.assertFalse(check.check(request=bad)["ready_for_public_market_checks"])

if __name__=="__main__":
    unittest.main()
