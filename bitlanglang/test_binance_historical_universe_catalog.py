#!/usr/bin/env python3
import unittest,urllib.parse,xml.etree.ElementTree as ET
import binance_historical_universe_catalog as c

NS="http://s3.amazonaws.com/doc/2006-03-01/"
def page(symbols,more=False,token=None):
    root=ET.Element("{"+NS+"}ListBucketResult")
    ET.SubElement(root,"{"+NS+"}Prefix").text=c.PREFIX
    ET.SubElement(root,"{"+NS+"}IsTruncated").text="true" if more else "false"
    if token:ET.SubElement(root,"{"+NS+"}NextContinuationToken").text=token
    for s in symbols:
        group=ET.SubElement(root,"{"+NS+"}CommonPrefixes")
        ET.SubElement(group,"{"+NS+"}Prefix").text=c.PREFIX+s+"/"
    return ET.tostring(root)

class HistoricalSpotCatalogTests(unittest.TestCase):
    def test_multi_page_historical_catalog_and_pit_guards(self):
        symbols=["BTCUSDT"]+[f"T{i:03d}USDT" for i in range(100)]+["TUSDT","PASTUSDT","EURBTC","INVALID-USDT","币安人生USDT"]
        received=[]
        def getter(url):
            values=urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
            self.assertEqual(values["prefix"],[c.PREFIX])
            self.assertEqual(values["list-type"],["2"])
            self.assertEqual(values["delimiter"],["/"])
            received.append(url)
            return page(symbols[:60],True,"next-token") if len(received)==1 else page(symbols[60:])
        obj=c.list_symbol_prefixes(fetch=getter)
        self.assertEqual(obj["status"],"PASS_OFFICIAL_ARCHIVE_CATALOG_ONLY")
        self.assertEqual(obj["s3_listing_pages"],2)
        self.assertEqual(obj["archived_usdt_ascii_count"],103)
        self.assertIn("PASTUSDT",obj["archived_usdt_ascii_symbols"])
        self.assertIn("TUSDT",obj["archived_usdt_ascii_symbols"])
        self.assertIn("INVALID-USDT",obj["unusual_usdt_symbols"])
        self.assertIn("币安人生USDT",obj["archived_usdt_symbols"])
        self.assertEqual(obj["archived_usdt_total_count"],105)
        self.assertFalse(obj["historical_day_membership_certified"])
        self.assertFalse(obj["original_P2_full_market_rank_certified"])
    def test_failed_listing_is_never_a_partial_catalog(self):
        def fake(url):
            return page(["BTCUSDT"],True,None)
        with self.assertRaisesRegex(ValueError,"PAGINATION"):
            c.list_symbol_prefixes(fetch=fake)
    def test_current_archive_roster_comparison_keeps_legacy_and_new(self):
        result=c.compare_rosters(["BTCUSDT","TUSDT","币安人生USDT"],["BTCUSDT","NEWUSDT"])
        self.assertEqual(result["archived_and_current_count"],1)
        self.assertEqual(result["archive_only_count"],2)
        self.assertEqual(result["current_only_count"],1)
        self.assertTrue(result["not_a_delisting_classification"])
        with self.assertRaisesRegex(ValueError,"DUPLICATE"):
            c.compare_rosters(["BTCUSDT","BTCUSDT"],["BTCUSDT"])

    def test_prefix_consistency(self):
        malformed=page(["BTCUSDT"]).replace(c.PREFIX.encode(),b"wrong/prefix/")
        with self.assertRaisesRegex(ValueError,"PREFIX"):
            c.list_symbol_prefixes(fetch=lambda _:malformed)

if __name__=="__main__":unittest.main()
