"""v1.6 ALFRED PIT strict vintage/embargo/no-fallback gates; synthetic only."""
import datetime as dt
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent))
import sqqq_v16_alfred_pit as m
from test_sqqq_v12_optimize import fixture


def version(day,known_on,value,last="9999-12-31"):
    return (dt.date.fromisoformat(day),dt.date.fromisoformat(known_on),
            dt.date.fromisoformat(last),value)


class PITGates(unittest.TestCase):
    def setUp(self):
        self.rows=[
            version("2020-02-03","2020-02-04",10.),
            version("2020-02-28","2020-02-28",14.,last="2020-03-02"),
            version("2020-02-28","2020-03-03",44.),
            version("2020-03-02","2020-03-03",50.)]

    def test_revised_observation_never_leaks_to_prior_vintage(self):
        prior=m.latest_asof(self.rows,dt.date(2020,3,2),10)
        future=m.latest_asof(self.rows,dt.date(2020,3,5),10)
        self.assertEqual(prior["value"],14.)
        self.assertEqual(future["value"],50.)
        earlier=m.latest_asof(self.rows,dt.date(2020,2,27),10)
        self.assertIsNone(earlier)

    def test_same_observation_revisions_keep_interval(self):
        revised=[
            version("2020-02-03","2020-02-04",10.,last="2020-03-02"),
            version("2020-02-03","2020-03-03",999.)]
        prior=m.latest_asof(revised,dt.date(2020,3,2),50)
        self.assertEqual(prior["value"],10.)
        after=m.latest_asof(revised,dt.date(2020,3,4),50)
        self.assertEqual(after["value"],999.)

    def test_stale_and_future_values_fail_closed(self):
        self.assertIsNone(m.latest_asof(self.rows,dt.date(2020,3,2),1))
        only_future=[version("2020-03-09","2020-03-09",60.)]
        self.assertIsNone(m.latest_asof(only_future,dt.date(2020,3,6),10))
        with self.assertRaisesRegex(ValueError,"AMBIGUOUS_REALTIME_VINTAGE"):
            m.latest_asof([version("2020-02-28","2020-02-28",14.),
                           version("2020-02-28","2020-02-28",15.)],
                          dt.date(2020,3,2),10)

    def test_twenty_eight_day_delta_is_same_vintage_only(self):
        rows=[version("2020-01-31","2020-02-01",9.,last="2020-02-27"),
              version("2020-01-31","2020-02-28",13.),
              version("2020-02-28","2020-02-29",18.)]
        d=m.change_28d(rows,dt.date(2020,3,3),10)
        self.assertEqual(d["delta"],5.)
        self.assertEqual(d["previous_date"],"2020-01-31")

    def test_realtime_payload_schema_rejects_current_charts(self):
        rows={"output_type":1,"observations":[{
            "date":"2020-02-03","realtime_start":"2020-02-04",
            "realtime_end":"2020-03-04","value":"15.5"}]}
        self.assertEqual(m.scan_observation(rows,"VIXCLS")[0][3],15.5)
        with self.assertRaisesRegex(ValueError,"FRED_OUTPUT_TYPE"):
            m.scan_observation({"output_type":4,"observations":rows["observations"]},"VIXCLS")
        with self.assertRaisesRegex(ValueError,"NEGATIVE_VOL"):
            m.scan_observation({"output_type":1,"observations":[{
                **rows["observations"][0],"value":"-1"}]},"VIXCLS")

    def test_weekly_macro_cutoff_is_two_finished_trading_sessions(self):
        bars=fixture(520,lambda i:110.)
        rows=[]
        # Historical observations always published next calendar day; all
        # values may be used only after the weekly 2-NYSE-session embargo.
        for b in bars:
            day=b["date"]
            rows.append((day,day+dt.timedelta(days=1),dt.date(9999,12,31),24.))
        versions={s:rows for s in m.SERIES}
        ws=m.completed_week_features(bars,versions)
        valid=[(d,x) for d,x in ws.items() if x["status"]=="PIT_TWO_SESSION_PASS"]
        self.assertTrue(valid)
        day,item=valid[-1]
        ix=next(i for i,b in enumerate(bars) if b["date"].isoformat()==day)
        self.assertEqual(item["vintage_cutoff"],bars[ix-2]["date"].isoformat())
        self.assertTrue(item["vintage_cutoff"]<day)

    def test_price_overlay_cannot_substitute_unknown_macro(self):
        price={"2020-02-28":{"cap":None,"label":"NONE"}}
        bad={"2020-02-28":{"status":"BLOCKED_PIT_GAP","vintage_cutoff":"2020-02-26"}}
        with self.assertRaisesRegex(ValueError,"BLOCK_MACRO_INCOMPLETE"):
            m.overlay_prices(price,bad,"VIX_OR_HY")
        good={"2020-02-28":{"status":"PIT_TWO_SESSION_PASS",
            "vintage_cutoff":"2020-02-26",
            "macro_flags":{k:(k=="VIX_OR_HY") for k in m.SIGNALS}}}
        applied=m.overlay_prices(price,good,"VIX_OR_HY")
        self.assertEqual(applied["2020-02-28"]["cap"],.2)
        self.assertEqual(applied["2020-02-28"]["macro_cutoff"],"2020-02-26")
        with self.assertRaisesRegex(ValueError,"UNREGISTERED_MACRO_RULE"):
            m.overlay_prices(price,good,"MADE_UP")

    def test_missing_key_returns_explicit_blocked_never_promotes(self):
        bars=fixture(520,lambda i:110.)
        with patch.object(m,"read_verified",return_value=(bars,{"source":"synthetic"})):
            res=m.study(Path("unused"),key="")
        self.assertEqual(res["status"],"BLOCKED_NO_FRED_API_KEY")
        self.assertFalse(res["macros_in_backtest"])
        self.assertFalse(res["champion_promoted"])
        self.assertFalse(res["automatic_orders_enabled"])

    def test_missing_pit_rows_cannot_create_false_success(self):
        bars=fixture(520,lambda i:110.)
        with patch.object(m,"read_verified",return_value=(bars,{"source":"synthetic"})):
            with patch.object(m,"official_versions",side_effect=lambda series,*a,**kw:([],{
                "series":series,"version_rows_complete":True})):
                res=m.study(Path("unused"),key="a"*32)
        self.assertEqual(res["status"],"BLOCKED_PIT_GAPS")
        self.assertTrue(res["macro_results_unavailable"])
        self.assertFalse(res["champion_promoted"])

    def test_official_alfred_api_pagination_count_and_hash(self):
        import io
        import json
        from urllib.parse import parse_qs,urlparse
        saved_urls=[]
        def response(req,timeout=0):
            saved_urls.append(req.full_url)
            q=parse_qs(urlparse(req.full_url).query)
            self.assertEqual(q["output_type"],["1"])
            self.assertEqual(q["realtime_start"],["2019-01-01"])
            self.assertEqual(q["realtime_end"],["2020-03-01"])
            payload={"realtime_start":"2019-01-01","realtime_end":"2020-03-01",
                     "output_type":1,"offset":0,"count":2,
                     "observations":[{"date":"2020-01-01",
                         "realtime_start":"2020-01-02",
                         "realtime_end":"9999-12-31","value":"13.0"},
                         {"date":"2020-01-02",
                          "realtime_start":"2020-01-03",
                          "realtime_end":"9999-12-31","value":"14.0"}]}
            raw=io.BytesIO(json.dumps(payload).encode())
            return raw
        rows,audit=m.official_versions("VIXCLS","a"*32,"2019-01-01",
                                     "2020-03-01",opener=response)
        self.assertEqual(len(rows),2)
        self.assertEqual(audit["count"],2)
        self.assertEqual(len(audit["response_pages_sha256"]),1)
        self.assertEqual(audit["provider"],"ALFRED_FRED_API")
        self.assertEqual(len(saved_urls),1)
        # URL itself is never stored in audit because it contains an API key.
        self.assertNotIn("a"*32,str(audit))

    def test_alfred_response_wrong_vintage_rejected(self):
        import io,json
        payload={"realtime_start":"2026-10-13","realtime_end":"2026-10-13",
                 "offset":0,"count":1,"output_type":1,
                 "observations":[{"date":"2020-02-28",
                     "realtime_start":"2020-02-28",
                     "realtime_end":"2026-10-13","value":"15"}]}
        def wrong(req,timeout=0):
            return io.BytesIO(json.dumps(payload).encode())
        with self.assertRaisesRegex(ValueError,"ALFRED_REQUEST_RESPONSE_MISMATCH"):
            m.official_versions("VIXCLS","a"*32,
                                 "2019-01-01","2020-03-01",opener=wrong)

    def test_invalid_api_key_is_rejected_before_http(self):
        with self.assertRaisesRegex(ValueError,"MISSING_OR_UNAPPROVED"):
            m.official_versions("VIXCLS","invalid",
                                 "2019-01-01","2020-03-01")


if __name__=="__main__":
    unittest.main()
