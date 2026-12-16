"""Append-only checkpoints. Keep R01-17 catalog generation separate."""
from pathlib import Path
import json,csv
def put(file,x):
    Path(file).write_text(json.dumps(x,indent=2,ensure_ascii=False,allow_nan=False)+"\n",encoding="utf8")
def read(file):
    return json.loads(Path(file).read_bytes())
def checkpoint(titles,queue):
    s=read("state.json")
    for n,t in titles.items():
        assert n==len(s["completed"])+1
        assert Path(f"r{n:02}/state.md").exists()
        s["completed"].append(f"R{n:02} "+t)
    s["next"]=[dict(id=f"R{i:02}",hypothesis=h,action=a) for i,h,a in queue]
    put("state.json",s)
def append_screens(ledger,folder):
    artifact=folder+("/revised.csv" if folder=="r1671" else "/scores.csv")
    with open(artifact,encoding="utf8") as f:
        for row in csv.DictReader(f):
            ledger.append(dict(id=folder+"-"+row["id"],asset=row["asset"],stage="L1",skill=None if folder=="r1566" and row["n"]=="0" and row["outcome"]=="BLOCKED" else float(row["skill"]),
               n=int(row["n"]),outcome=row.get("outcome") or ("EXPLORATORY" if row["pass_screen"]=="True" else "REJECTED"),
               path=artifact))
            if folder in ("r421","r422"):
                ledger[-1]["metric"]="reversal_Brier_vs_C"
            if folder in ("r424","r425"):
                ledger[-1]["metric"]="quarter_"+row["measure"]+"_MSE_vs_C"
            if folder in ("r427","r428","r429"):
                ledger[-1]["metric"]={"r427":"SPF_extension_MSE","r428":"SPF_extension_Brier","r429":"slope_Brier"}[folder]
            if folder in ("r433","r434","r435","r436"):
                ledger[-1]["metric"]="turn_Brier" if folder=="r435" else "first_release_MSE" if folder=="r436" else "quarter_log_return_MSE"
            if folder in ("r439","r440","r442","r443"):
                ledger[-1]["metric"]="monthly_turn_Brier" if folder in ("r439","r440") else "monthly_return_MSE" if folder=="r442" else "monthly_vol_MSE"
            if folder in ("r445","r446","r448","r449"):
                ledger[-1]["metric"]={"r445":"contraction_Brier","r446":"survey_error_log_magnitude_MSE",
                  "r448":"return_MSE","r449":"log_vol_MSE"}[folder]
            if folder=="r453":ledger[-1]["metric"]="turn_Brier_vs_C"
            if folder in ("r460","r461","r462"):
                ledger[-1]["metric"]="carry_vol_MSE" if folder=="r461" or row["id"].endswith("-vol") else "carry_return_MSE"
            if folder in ("r467","r468","r469"):
                ledger[-1]["metric"]={"r467":"monthly_macro_MSE","r468":"quarter_first_MSE","r469":"quarter_asset_MSE"}[folder]
            if folder in ("r472","r473","r474","r476","r477"):
                ledger[-1]["metric"]={"r474":"6m_change_Brier","r476":"monthly_return_MSE","r477":"monthly_vol_MSE"}.get(folder,"6m_change_MSE")
            if folder=="r481":ledger[-1]["metric"]="first_growth_direction_Brier"
            if folder in ("r486","r487","r489","r490"):
                ledger[-1]["metric"]={"r487":"yoy_direction_Brier","r489":"new_3m_MSE"}.get(folder,"yoy_change_MSE")
            if folder in ("r493","r494","r495","r497"):
                ledger[-1]["metric"]="ACM_estimate_MSE" if folder!="r497" else "GS10_change_MSE"
            if folder in ("r500","r501","r502","r503","r504","r505"):
                ledger[-1]["metric"]="stock_bond_fisher_MSE" if folder<"r503" else "stock_bond_sign_Brier"
            if folder in ("r509","r510","r511"):ledger[-1]["metric"]="stock_bond_reversal_Brier"
            if folder in ("r535","r536","r537","r538","r539","r540"):
                ledger[-1]["metric"]=["weekly_log_return_MSE","weekly_log_rms_MSE","weekly_risk_change_Brier"][(int(folder[1:])-535)%3]
            if folder in ("r552","r553","r555","r556","r557"):
                ledger[-1]["metric"]={"r552":"annual_first_MSE","r553":"annual_error_MSE","r555":"reversal_Brier",
                     "r556":"quarter_return_MSE","r557":"quarter_vol_MSE"}[folder]
            if folder in ("r574","r575","r576","r577"):
                ledger[-1]["metric"]="annual_down_Brier" if folder in ("r574","r576") else "annual_draw_MSE"
            if folder in ("r585","r588","r589","r590"):
                ledger[-1]["metric"]={"r585":"component_turn_Brier_vs_F","r588":"breadth_turn_Brier",
                    "r589":"breadth_growth_MSE","r590":"breadth_return_MSE"}[folder]
            if folder in ("r594","r595","r596"):ledger[-1]["metric"]="monthly_complete_window_MSE"
            if folder in ("r645","r646","r647","r648","r649"):
                ledger[-1]["metric"]="labor_breadth_MSE"
            if folder in ("r657","r658","r660","r661"):
                ledger[-1]["metric"]={"r657":"next_revision_MSE","r658":"annual_revision_MSE",
                 "r660":"first_minus_survey_MSE","r661":"quarter_return_MSE"}[folder]
            if folder in ("r663","r664","r665","r667","r668"):
                ledger[-1]["metric"]={"r667":"energy_sector_return_MSE","r668":"energy_sector_vol_MSE"}.get(folder,"CPI_3m_MSE")
            if folder in ("r673","r674","r675"):
                ledger[-1]["metric"]="industry_output_MSE" if folder=="r673" else "relative_return_MSE"
            if folder in ("r679","r680"):ledger[-1]["metric"]="industry_revision_"+row["id"]+"_MSE"
            if folder in ("r686","r687","r688"):
                ledger[-1]["metric"]={"r686":"corporate_growth_MSE","r687":"profit_macro_MSE","r688":"profit_asset_MSE"}[folder]
            if folder in ("r693","r694"):ledger[-1]["metric"]="policy_action_Brier"
            if folder in ["r707","r708","r709","r710"]:ledger[-1]["metric"]={"r707":"housing_first_MSE","r708":"housing_decline_Brier","r709":"housing_asset_MSE","r710":"financial_housing_MSE"}[folder]
            if folder in ["r713","r714","r715","r716"]:ledger[-1]["metric"]={"r713":"mortgage_housing_MSE","r714":"housing_lag_MSE","r715":"housing_h2_MSE","r716":"housing_h2_Brier"}[folder]
            if folder in ["r723","r724","r725"]:ledger[-1]["metric"]={"r723":"FX_change_MSE","r724":"FX_vol_MSE","r725":"FX_macro_MSE"}[folder]
            if folder in ["r733","r734"]:ledger[-1]["metric"]={"r733":"sector_debt_annual_first_MSE","r734":"sector_debt_asset_MSE"}[folder]
            if folder in ["r738","r739"]:ledger[-1]["metric"]={"r738":"macro_quantile_loss","r739":"sector_quantile_loss"}[folder]
            if folder in ["r760"]:ledger[-1]["metric"]={"r760":"annual_spf_error_MSE"}[folder]
            if folder in ["r765"]:ledger[-1]["metric"]={"r765":"annual_turn_Brier"}[folder]
            if folder in ["r771","r772"]:ledger[-1]["metric"]={"r771":"annual_timing_asset_MSE","r772":"annual_timing_direction_Brier"}[folder]
            if folder in ["r779","r780"]:ledger[-1]["metric"]={"r779":"mbos_macro_MSE","r780":"mbos_asset_MSE"}[folder]
            if folder in ["r785","r786"]:ledger[-1]["metric"]={"r785":"early_mbos_macro_MSE","r786":"early_mbos_sector_MSE"}[folder]
            if folder in ["r825","r826","r827"]:ledger[-1]["metric"]={"r825":"gas_CPI_now_MSE","r826":"gas_CPI_next_MSE","r827":"gas_core_MSE"}[folder]
            if folder in ["r843","r844"]:ledger[-1]["metric"]={"r843":"CPI_update_5day_return_MSE","r844":"CPI_update_5day_risk_MSE"}[folder]
            if folder in ["r849"]:ledger[-1]["metric"]={"r849":"Cleveland_residual_MSE"}[folder]
            if folder in ["r856","r857"]:ledger[-1]["metric"]={"r856":"post_CPI_five_return_MSE","r857":"post_CPI_five_risk_MSE"}[folder]
            if folder in ["r863","r864","r865"]:ledger[-1]["metric"]={"r863":"credit_mix_macro_MSE","r864":"credit_mix_rates_MSE","r865":"credit_mix_sector_MSE"}[folder]
            if folder in ["r879","r880"]:ledger[-1]["metric"]={"r879":"SCE_macro_MSE","r880":"SCE_market_MSE"}[folder]
            if folder in ["r897","r898","r899"]:ledger[-1]["metric"]={"r897":"inventory_growth_prices_MSE","r898":"inventory_credit_MSE","r899":"inventory_assets_MSE"}[folder]
            if folder in ["r906"]:ledger[-1]["metric"]={"r906":"direct_vs_implied_sales_MSE"}[folder]
            if folder in ["r912"]:ledger[-1]["metric"]={"r912":"turn_revision_survival_Brier"}[folder]
            if folder in ["r927","r928","r929"]:ledger[-1]["metric"]={"r927":"duration_labor_MSE","r928":"duration_macro_MSE","r929":"duration_asset_MSE"}[folder]
            if folder in ["r935","r936"]:ledger[-1]["metric"]={"r935":"real_bill_annual_error_MSE","r936":"real_bill_asset_MSE"}[folder]
            if folder in ["r943","r944"]:ledger[-1]["metric"]={"r943":"split_yield_macro_MSE","r944":"split_yield_industry_MSE"}[folder]
            if folder in ["r965"]:ledger[-1]["metric"]={"r965":"multi_month_macro_MSE"}[folder]
            if folder in ["r987"]:ledger[-1]["metric"]={"r987":"quarter_first_turn_Brier"}[folder]
            if folder in ["r1020"]:ledger[-1]["metric"]={"r1020":"multi_clock_minimum_mse_brier_gain"}[folder]
            if folder in ["r1024"]:ledger[-1]["metric"]={"r1024":"quarterly_credit_conditional_MSE"}[folder]
            if folder in ["r1041"]:ledger[-1]["metric"]={"r1041":"payroll_minimum_mse_brier_gain"}[folder]
            if folder in ["r1053"]:ledger[-1]["metric"]={"r1053":"policy_MSE_or_first_move_Brier"}[folder]
            if folder in ["r1059"]:ledger[-1]["metric"]={"r1059":"employment_real_minimum_MSE_gain"}[folder]
            if folder in ["r1065"]:ledger[-1]["metric"]={"r1065":"dual_release_return_MSE"}[folder]
            if folder in ["r1094"]:ledger[-1]["metric"]={"r1094":"next_report_confirmation_Brier"}[folder]
            if folder in ["r1119"]:ledger[-1]["metric"]={"r1119":"intraday_log_RMS_release_MSE"}[folder]
            if folder in ["r1133"]:ledger[-1]["metric"]={"r1133":"async_price_or_log_risk_MSE"}[folder]
            if folder in ["r1139"]:ledger[-1]["metric"]={"r1139":"fixed_end_remaining_return_MSE"}[folder]
            if folder in ["r1146"]:ledger[-1]["metric"]={"r1146":"market_to_turn_Brier"}[folder]
            if folder in ["r1152"]:ledger[-1]["metric"]={"r1152":"multiclass_and_future_Brier_min_gain"}[folder]
            if folder in ["r1163"]:ledger[-1]["metric"]={"r1163":"future_only_MSE_Brier_gain"}[folder]
            if folder in ["r1175"]:ledger[-1]["metric"]={"r1175":"conditional_CRPS_or_tail_Brier"}[folder]
            if folder in ["r1182"]:ledger[-1]["metric"]={"r1182":"oil_high_macro_MSE"}[folder]
            if folder in ["r1188"]:ledger[-1]["metric"]={"r1188":"oil_high_asset_MSE"}[folder]
            if folder in ["r1195"]:ledger[-1]["metric"]={"r1195":"conditional_monthly_MSE"}[folder]
            if folder in ["r1209"]:ledger[-1]["metric"]={"r1209":"first_policy_reversal_Brier"}[folder]
            if folder in ["r1222"]:ledger[-1]["metric"]={"r1222":"ECB_OIS_currency_MSE"}[folder]
            if folder in ["r1229"]:ledger[-1]["metric"]={"r1229":"rate_equity_fx_MSE"}[folder]
            if folder in ["r1240"]:ledger[-1]["metric"]={"r1240":"CFNAI_breadth_MSE_or_Brier"}[folder]
            if folder in ["r1247"]:ledger[-1]["metric"]={"r1247":"CFNAI_market_MSE"}[folder]
            if folder in ["r1259"]:ledger[-1]["metric"]={"r1259":"activity_beyond_VIX_RMS_MSE"}[folder]
            if folder in ["r1271"]:ledger[-1]["metric"]={"r1271":"macro_update_VIX_adjustment_MSE"}[folder]
            special={"r1278":"financial_conditions_MSE","r1283":"CPI_exclusion_MSE","r1289":"first_CPI_warning_Brier",
                     "r1301":"distinct_macro_intervals_MSE","r1309":"loan_quantity_MSE","r1316":"bank_relative_quantity_MSE","r1321":"consumer_credit_growth_MSE"}
            if folder in special:ledger[-1]["metric"]=special[folder]
            if folder=="r1297":
                ledger[-1]["metric"]="CPI_repricing_"+row["measure"]+("_Brier" if row["measure"]=="direction" else "_MSE")
            if folder in ["r1330"]:ledger[-1]["metric"]={"r1330":"monthly_financial_windows_Brier"}[folder]
            if folder in ["r1336"]:ledger[-1]["metric"]={"r1336":"weekly_credit_direction_Brier"}[folder]
            if folder=="r1344":ledger[-1]["metric"]="credit_rewrite_"+row["measure"]+"_MSE"
            if folder=="r1373":ledger[-1]["metric"]="credit_interaction_"+row["measure"]+"_MSE"
            if folder in ["r1385"]:ledger[-1]["metric"]={"r1385":"credit_sign_survival_Brier"}[folder]
            if folder=="r1405":ledger[-1]["metric"]="gdpnow_"+row["measure"]+"_MSE"
            if folder in ["r1434"]:ledger[-1]["metric"]={"r1434":"insured_payroll_Brier"}[folder]
            if folder=="r1443":ledger[-1]["metric"]="claims_"+row["measure"]+"_MSE"
            if folder in ["r1449"]:ledger[-1]["metric"]={"r1449":"weekly_labor_macro_MSE"}[folder]
            if folder in ["r1465"]:ledger[-1]["metric"]={"r1465":"real_policy_macro_MSE"}[folder]
            if folder=="r1472":ledger[-1]["metric"]="policy_yield_"+row["measure"]+"_MSE"
            if folder in ["r1495"]:ledger[-1]["metric"]={"r1495":"eu_credit_next_survey_MSE"}[folder]
            if folder in ["r1504"]:ledger[-1]["metric"]={"r1504":"ECB_deposit_rate_net_MSE"}[folder]
            if folder=="r1510":ledger[-1]["metric"]="ECB_FX_"+row["measure"]+"_MSE"
            if folder in ["r1532"]:ledger[-1]["metric"]={"r1532":"ECB_fixed_annual_revision_MSE"}[folder]
            if folder=="r1540":ledger[-1]["metric"]="SPF_FX_"+row["measure"]+"_MSE"
            if folder in ["r1566"]:ledger[-1]["metric"]={"r1566":"MRO_DFR_quarter_MSE_vs_announced_hold"}[folder]
            if folder in ["r1575"]:ledger[-1]["metric"]={"r1575":"MRO_FX_MSE_increment_vs_C"}[folder]
            if folder=="r1580":ledger[-1]["metric"]="EURUSD_MSE_vs_"+("hold" if row["model"]=="direct" else "C")
            if folder in ["r1589"]:ledger[-1]["metric"]={"r1589":"EUR_oil_MSE_vs_C"}[folder]
            if folder in ["r1600"]:ledger[-1]["metric"]={"r1600":"energy_revision_MSE_vs_C"}[folder]
            if folder=="r1608":ledger[-1]["metric"]="BRENT_MSE_vs_"+("hold" if row["model"]=="direct" else "C")
            if folder in ["r1622"]:ledger[-1]["metric"]={"r1622":"Brent_turn_Brier_vs_C"}[folder]
            if folder in ["r1629"]:ledger[-1]["metric"]={"r1629":"Brent_release_MSE_vs_C"}[folder]
            if folder in ["r1649"]:ledger[-1]["metric"]={"r1649":"HICP_EA_FX_MSE_vs_C"}[folder]
            if folder in ["r1671"]:ledger[-1]["metric"]={"r1671":"EA_release_news_MSE_vs_C"}[folder]
            if folder in ["r1678"]:ledger[-1]["metric"]={"r1678":"EA_release_asset_MSE_vs_C"}[folder]
            if folder in ["r1693"]:ledger[-1]["metric"]={"r1693":"EA_M3_loan_growth_MSE_vs_C"}[folder]
            if folder in ["r1707"]:ledger[-1]["metric"]={"r1707":"EA_money_growth_MSE_vs_C"}[folder]
            if folder in ["r1729"]:ledger[-1]["metric"]={"r1729":"HICP_pre_flash_MSE_vs_C"}[folder]
            if folder in ["r1741"]:ledger[-1]["metric"]={"r1741":"EA_YC_increment_MSE_vs_C"}[folder]
            if folder in ["r1761"]:ledger[-1]["metric"]={"r1761":"MIR_first_cost_MSE_vs_C"}[folder]
            if folder in ["r1776"]:ledger[-1]["metric"]={"r1776":"EA_house_mortgage_MSE_vs_C"}[folder]
            if folder in ["r1783"]:ledger[-1]["metric"]={"r1783":"EA_gap_price_MSE_vs_C"}[folder]
            if folder in ["r1793"]:ledger[-1]["metric"]={"r1793":"PPI_to_HICP_flash_MSE_vs_C"}[folder]
            if folder in ["r1801"]:ledger[-1]["metric"]={"r1801":"EA_HICP_innovation_MSE_vs_C"}[folder]
            if folder in ["r1816"]:ledger[-1]["metric"]={"r1816":"Beige_IP_growth_MSE_vs_C"}[folder]
            if folder in ["r1837"]:ledger[-1]["metric"]={"r1837":"MSE_vs_C"}[folder]
            if folder=="r413":
                ledger[-1]["metric"]="first_real_GDP_growth_MSE_vs_C"
            if folder in ("r328","r329"):
                ledger[-1]["metric"]="open_log_range_MSE" if folder=="r328" else "open_positive_MSE"
            if folder=="r318":
                ledger[-1]["metric"]="positive_log_excursion_MSE"
            if folder in ("r305","r308"):
                ledger[-1]["metric"]="NY1500_1600_log_range_MSE" if folder=="r305" else "NY0815_0845_log_range_MSE"
            if folder in ("r277","r286"):
                ledger[-1]["metric"]="Fisher_z_MSE" if row["id"].endswith("-z") else "log_relative_RV_MSE"
            if folder in ["r265","r266"]:
                assert row["pass_screen"]=="False"
                ledger[-1]["outcome"]="BLOCKED"
                ledger[-1]["metric"]="Fisher_z_MSE" if folder=="r265" else "log_relative_RV_MSE"
            if folder=="r98" or (folder in ("r101","r107","r158","r239","r177","r210") and row["id"]=="remaining"):
                ledger[-1]["metric"]="log_ratio_MSE"
            if folder=="r201":
                ledger[-1]["metric"]="next_day_log_RV_MSE"
            if folder=="r172":
                ledger[-1]["metric"]="absolute_log_return_MSE" if row["asset"]=="Z2ALTUSDT" else "log_range_MSE"
            if folder=="r155":
                ledger[-1]["metric"]="cross_section_fraction_MSE"
            if folder=="r377":
                ledger[-1]["metric"]="NY1345_1415_log_range_MSE"
            if folder in ("r354","r355"):
                ledger[-1]["metric"]="NY1245_log_range_MSE" if folder=="r354" else "NY1145_log_range_MSE"
            if folder in ("r342","r343"):
                ledger[-1]["metric"]="20UTC_absolute_log_return_MSE"
            if folder=="r51":
                ledger[-1]["metric"]="absolute_log_return_MSE_vs_weekend"
            if folder=="r45":
                ledger[-1]["metric"]="pinball_0.90"
            if folder=="r38":
                ledger[-1]["metric"]="log_ratio_MSE"
            if folder in ("r28","r35","r50","r62","r146","r175"):
                ledger[-1]["metric"]="log_range_MSE"
def extend(ledger):
    for n in range(18,1+len(read("state.json")["completed"])):
        folder=f"r{n:02}"
        if Path(folder+"/scores.csv").exists():
            append_screens(ledger,folder)
        elif n==718:
            g=read("r718/results.json")
            ledger.append(dict(id="US-HOUSING-G2",asset="ROUTPUT",stage="L2",metric="real_growth_first_h2_MSE",
                  skill=g["tests"]["C"]["skill"],n=g["n"],outcome=g["status"],path="r718/results.json"))
        elif n==768:
            g=read("r768/results.json")
            ledger.append(dict(id="US-SPF-ANNUAL-TIMING",asset="ROUTPUT",stage="L2",metric="annual_turn_Brier",
                  skill=g["tests"]["C"]["skill"],n=g["n"],outcome=g["status"],path="r768/results.json"))
        elif n in (973,979,980):
            table=f"r{n}/comparisons.csv"
            with open(table,encoding="utf8") as fp:
                for row in csv.DictReader(fp):
                    name=f"r{n}-"+"-".join(row[x] for x in ["event","asset","regime","h","measure"])
                    ledger.append(dict(id=name,asset=row["asset"],stage="L1",n=int(row["n"]),outcome=row["outcome"],
                       skill=float(row["C_gain"]),metric=("SEGMENT_" if n!=979 else "LONG_")+row["measure"]+("_Brier" if row["measure"]=="direction" else "_MSE"),
                       path=table))
        elif n==1113:
            with open("r1113/comparisons.csv",encoding="utf8") as fp:
                for row in csv.DictReader(fp):
                    name="r1113-"+"-".join(row[x] for x in ["event","asset","minutes","measure"])
                    ledger.append(dict(id=name,asset=row["asset"],stage="L1",n=int(row["n"]),outcome=row["outcome"],
                       skill=float(row["C_gain"]),metric="INTRADAY_"+row["measure"]+("_Brier" if row["measure"]=="direction" else "_MSE"),
                       path="r1113/comparisons.csv"))
        elif n==1046:
            with open("r1046/comparisons.csv",encoding="utf8") as fp:
                for row in csv.DictReader(fp):
                    name="r1046-"+"-".join(row[x] for x in ["event","asset","stage","h","measure"])
                    ledger.append(dict(id=name,asset=row["asset"],stage="L1",n=int(row["n"]),outcome=row["outcome"],
                       skill=float(row["C_gain"]),metric="OPEN_"+row["measure"]+("_Brier" if row["measure"]=="direction" else "_MSE"),
                       path="r1046/comparisons.csv"))
        elif n==1012:
            with open("r1012/comparisons.csv",encoding="utf8") as fp:
                for row in csv.DictReader(fp):
                    name="r1012-"+"-".join(row[x] for x in ["added","asset","regime","h","measure"])
                    ledger.append(dict(id=name,asset=row["asset"],stage="L1",n=int(row["n"]),outcome=row["outcome"],
                       skill=float(row["C_gain"]),metric="SLOOS_"+row["measure"]+("_Brier" if row["measure"]=="direction" else "_MSE"),
                       path="r1012/comparisons.csv"))
        elif n==1260:
            for g in read("r1260/results.json")["groups"]:
                ledger.append(dict(id="VIX-OFFSET-"+str(g["h"]),asset="Market",stage="L2",n=g["n"],outcome=g["status"],
                      skill=g["skill"],metric="vs_raw_VIX_log_market_RMS_MSE",path="r1260/results.json"))
        elif n==1197:
            g=read("r1197/results.json")
            ledger.append(dict(id="CREDIT-TO-POLICY-6",asset="FEDFUNDS",stage="L2",n=g["n"],outcome=g["status"],
                       skill=g["skill"],metric="credit_policy_MSE",path="r1197/results.json"))
        elif n==1817:
            for b in read("r1817/results.json")["groups"]:
                ledger.append(dict(id="US-BEIGE-IP-"+b["kind"],asset="INDPRO",stage="L2",n=b["n"],outcome=b["status"],
                     skill=b["skill"],metric="US_Beige_IP_MSE_vs_C",path="r1817/results.json"))
        elif n==1802:
            for b in read("r1802/results.json")["groups"]:
                ledger.append(dict(id="EA-FLASH-RETURN-"+b["asset"],asset=b["asset"],stage="L2",n=b["n"],outcome=b["status"],
                     skill=b["skill"],metric="EA_flash_63_MSE_vs_C",path="r1802/results.json"))
        elif n==1794:
            for b in read("r1794/results.json")["groups"]:
                ledger.append(dict(id="EA-PPI-FORECAST-"+str(b["h"]),asset="HICP",stage="L2",n=b["n"],outcome=b["status"],
                     skill=b["skill"],metric="PPI_flash_MSE_vs_C",path="r1794/results.json"))
        elif n==1784:
            b=read("r1784/results.json")
            ledger.append(dict(id="EA-CREDIT-GAP-SHORT",asset="short",stage="L2",n=b["n"],outcome=b["status"],
                  skill=b["skill"],metric="EA_credit_price_gap_MSE_vs_C",path="r1784/results.json"))
        elif n==1762:
            for b in read("r1762/results.json")["groups"]:
                ledger.append(dict(id="EA-POLICY-PASS-"+b["target"],asset=b["target"],stage="L2",n=b["n"],outcome=b["status"],
                     skill=b["skill"],metric="EA_bank_price_MSE_vs_C",path="r1762/results.json"))
        elif n==1742:
            for b in read("r1742/results.json")["groups"]:
                ledger.append(dict(id="EA-YIELD-"+b["source"]+"-"+b["curve"],asset=b["curve"],stage="L2",n=b["n"],outcome=b["status"],
                     skill=b["skill"],metric="EA_yield_risk_MSE_vs_C",path="r1742/results.json"))
        elif n==1730:
            for b in read("r1730/results.json")["groups"]:
                ledger.append(dict(id="EA-FLASH-ENERGY-"+str(b["cut"]),asset="HICP",stage="L2",n=b["n"],outcome=b["status"],
                     skill=b["skill"],metric="EA_flash_energy_MSE_vs_C",path="r1730/results.json"))
        elif n==1708:
            for b in read("r1708/results.json")["groups"]:
                ledger.append(dict(id="EA-RESTATED-TO-M-"+str(b["h"]),asset="DFR",stage="L2",n=b["n"],outcome=b["status"],
                     skill=b["skill"],metric="EA_policy_MSE_vs_C",path="r1708/results.json"))
        elif n==1694:
            for b in read("r1694/results.json")["groups"]:
                ledger.append(dict(id=f"EA-QUANTITY-L2-{b['source']}-{b['target']}-{b['h']}",asset=b["target"],stage="L2",n=b["n"],outcome=b["status"],
                     skill=b["skill"],metric="EA_loan_growth_MSE_vs_C",path="r1694/results.json"))
        elif n==1679:
            b=read("r1679/results.json")
            ledger.append(dict(id="EA-INDUSTRY-BTC-30",asset="BTCUSDT",stage="L2",n=b["n"],outcome=b["status"],
                     skill=b["skill"],metric="EA_industrial_BTC_risk_MSE_vs_C",path="r1679/results.json"))
        elif n==1672:
            for b in read("r1672/results.json")["groups"]:
                ledger.append(dict(id="EA-FLASH-TO-"+b["target"],asset=b["target"],stage="L2",n=b["n"],outcome=b["status"],
                     skill=b["skill"],metric="EA_flash_news_MSE_vs_C",path="r1672/results.json"))
        elif n==1650:
            for b in read("r1650/results.json")["groups"]:
                ledger.append(dict(id="EA-HICP-EURUSD-RISK-"+str(b["h"]),asset="EURUSD",stage="L2",n=b["n"],outcome=b["status"],
                     skill=b["skill"],metric="Eurostat_flash_risk_MSE_vs_C",path="r1650/results.json"))
        elif n==1642:
            b=read("r1642/results.json")
            ledger.append(dict(id="HICP-EA-RELEASE",asset="HICP",stage="L2",n=b["n"],outcome=b["status"],
                     skill=b["skill"],metric="conditional_Brier_vs_always_confirm",path="r1642/results.json"))
        elif n==1609:
            for b in read("r1609/results.json")["groups"]:
                if b["delay"] or b["measure"]=="fixed":continue
                ledger.append(dict(id="ECB-BRENT-Q3-"+b["measure"],asset="BRENT",stage="L2",n=b["n"],outcome=b["status"],
                      skill=b["skill"],metric="ECB_BRENT_Q3_MSE_vs_hold",path="r1609/results.json"))
        elif n==1582:
            for b in read("r1582/results.json")["groups"]:
                if b["role"]!="quarter":continue
                ledger.append(dict(id="ECB-FX-Q3-"+b["measure"],asset="EURUSD",stage="L2",n=b["n"],outcome=b["status"],
                      skill=b["skill"],metric="ECB_FX_Q3_MSE_vs_hold",path="r1582/results.json"))
        elif n==1569:
            for b in read("r1569/results.json")["groups"]:
                ledger.append(dict(id="ECB-MRO-RATE-"+str(b["h"]),asset="MRO",stage="L2",n=b["n"],outcome=b["status"],
                      skill=b["skill"],metric="ECB_MRO_avg_MSE_vs_hold",path="r1569/results.json"))
        elif n==1554:
            for b in read("r1554/results.json")["groups"]:
                ledger.append(dict(id="ECB-TAIL-"+b["axis"],asset=b["axis"],stage="L2",n=b["n"],outcome=b["status"],
                      skill=b["skill"],metric="ECB_worst_Brier_vs_empirical",path="r1554/results.json"))
        elif n==1546:
            for b in read("r1546/results.json")["groups"]:
                ledger.append(dict(id="ECB-RGDP-REFERENCE-"+str(b["h"]),asset="RGDP",stage="L2",n=b["n"],outcome=b["status"],
                      skill=b["skill"],metric="ECB_reference_MSE_vs_S",path="r1546/results.json"))
        elif n==1534:
            q=read("r1534/results.json")
            ledger.append(dict(id="ECB-GROWTH-REV-H2",asset="RGDP",stage="L2",n=q["n"],outcome=q["status"],
                skill=q["skill"],metric="ECB_annual_same_people_revision_MSE",path="r1534/results.json"))
        elif n==1511:
            q=read("r1511/results.json")
            ledger.append(dict(id="ECB-BLS-EURUSD-RISK-5",asset="EURUSD",stage="L2",n=q["n"],outcome=q["status"],
                skill=q["skill"],metric="ECB_known_EURUSD_log_risk_MSE",path="r1511/results.json"))
        elif n in [1497,1498]:
            q=read(folder+"/results.json")
            ledger.append(dict(id="ECB-DEMAND-"+str(n),asset="ECB_BLS_demand",stage="L2",n=q["n"],skill=q["skill"],
                     metric="ECB_demand_Cx_vs_C" if n==1497 else "ECB_demand_blend_vs_Cx",outcome=q["status"],path=folder+"/results.json"))
        elif n==1479:
            for b in read("r1479/results.json")["groups"]:
                ledger.append(dict(id="POLICY-REAL-M-"+str(b["h"]),asset="FEDFUNDS",stage="L2",n=b["n"],skill=b["skill"],
                      metric="real_rate_funding_MSE",outcome=b["status"],path="r1479/results.json"))
        elif n==1421:
            for b in read("r1421/results.json")["groups"]:
                ledger.append(dict(id="GDP-TURN-"+b["stage"],asset="GDPC1",stage="L2",n=b["n"],outcome=b["status"],
                      skill=b["skill"],metric="direction_accuracy_minus_current_SPF",path="r1421/results.json"))
        elif n==1374:
            for b in read("r1374/results.json")["groups"]:
                ledger.append(dict(id="CHECK-CREDIT-"+b["asset"]+"-"+str(b["h"]),asset=b["asset"],stage="L2",n=b["n"],
                  outcome=b["status"],skill=b["skill"],metric="conditional_"+b["measure"]+"_MSE",path="r1374/results.json"))
        elif n==1361:
            q=read("r1361/results.json")
            ledger.append(dict(id="CPI-TURN-CREDIT-TIMING",asset="NFCICREDIT",stage="L2",n=q["n"],outcome=q["status"],
                    skill=q["skill"],metric="credit_180d_timing_Brier",path="r1361/results.json"))
        elif n==1345:
            for b in read("r1345/results.json")["groups"]:
                ledger.append(dict(id="CHECK-WEEKLY-CREDIT-"+str(b["w"])+"-"+str(b["h"]),asset="NFCICREDIT",stage="L2",n=b["n"],
                  outcome=b["status"],skill=b["C_gain"],metric="first_week_distribution_Brier",path="r1345/results.json"))
        elif n==1310:
            for v in read("r1310/results.json")["groups"]:
                ledger.append(dict(id="CHECK-LOAN-STANDARDS-"+str(v["offset"]),asset="BUSLOANS",stage="L2",n=v["n"],
                   skill=v["C_gain"],metric="loan_growth_MSE",outcome=v["status"],path="r1310/results.json"))
        elif n==1291:
            for v in read("r1291/results.json")["groups"]:
                ledger.append(dict(id="CHECK-FIRST-"+v["axis"]+"-"+v["stage"],asset=v["axis"],stage="L2",n=v["n"],
                  skill=v["C_gain"],metric="first_CPI_warning_Brier",outcome=v["status"],path="r1291/results.json"))
        elif n==1122:
            for t in read("r1122/results.json")["groups"]:
                ledger.append(dict(id="CHECK-SPOT-"+t["event"]+"-"+t["asset"]+"-"+str(t["minutes"]),asset=t["asset"],
                 stage="L2",n=t["n"],outcome=t["status"],skill=t["C_gain"],metric="event_RMS_log_MSE",path="r1122/results.json"))
        elif n==1085:
            g=read("r1085/results.json")
            ledger.append(dict(id="P-I-6M-FIRST",asset="ipt",stage="L2",n=g["support"]["n"],outcome=g["status"],
                       skill=g["rate"]-g["reference"],metric="matched_frequency_difference",path="r1085/results.json"))
        elif n==1060:
            g=read("r1060/results.json")
            hit,=[v for v in g["details"] if v["b"]=="C" and v["power"]==2]
            ledger.append(dict(id="EMPLOY-IP-NOWCAST",asset="ipt",stage="L2",n=g["n"],outcome=g["status"],
                       skill=hit["gain"],metric="nowcast_MSE",path="r1060/results.json"))
        elif n==1033:
            g=read("r1033/results.json")
            ledger.append(dict(id="TURN-REACTION-I-MARKET-63",asset="Market",stage="L2",n=g["n"],outcome=g["status"],
                       skill=g["mean"],metric="mean_conditional_log_points",path="r1033/results.json"))
        elif n==981:
            g=read("r981/results.json")
            for r in g["summaries"]:
                if r["regime"]=="slow":
                    ledger.append(dict(id="LONG-FOMC-252-"+r["asset"],asset=r["asset"],stage="L2",n=r["n"],outcome=g["status"][r["asset"]],
                       skill=r["C_gain"],metric="annual_log_RMS_MSE",path="r981/results.json"))
        elif n==957:
            with open("r957/comparisons.csv",encoding="utf8") as fp:
                for row in csv.DictReader(fp):
                    name="r957-"+"-".join(row[x] for x in ["event","asset","regime","h","measure"])
                    ledger.append(dict(id=name,asset=row["asset"],stage="L1",n=int(row["n"]),outcome=row["outcome"],
                       skill=float(row["C_gain"]),metric="POST_"+row["measure"]+("_Brier" if row["measure"]=="direction" else "_MSE"),
                       path="r957/comparisons.csv"))
        elif n==961:
            g=read("r961/results.json")
            for k,h,m in [("HYG",5,"risk"),("GLD",63,"direction")]:
                r,=[a for a in g["summaries"] if a["asset"]==k]
                ledger.append(dict(id="POST-RELEASE-"+k+"-"+str(h),asset=k,stage="L2",n=r["n"],outcome=g["status"],
                  skill=r["C_gain"],metric="post_release_"+m+("_Brier" if m=="direction" else "_MSE"),path="r961/results.json"))
        elif n==837:
            for k,g in read("r837/results.json")["groups"].items():
                ledger.append(dict(id="US-RETAIL-FUEL-"+k,asset="CPI",stage="L2",metric="first_month_CPI_MSE",
                    skill=g["skill"],n=g["n"],outcome=g["status"],path="r837/results.json"))
        elif n==803:
            g=read("r803/results.json")
            ledger.append(dict(id="CN-PPI-CURRENT",asset="CN_PPI",stage="L2",metric="same_month_PPI_MSE",
                  skill=g["tests"]["C"]["skill"],n=g["n"],outcome=g["status"],path="r803/results.json"))
        elif n==670:
            g=read("r670/results.json")
            ledger.append(dict(id="US-ENERGY-OIL",asset="Oil",stage="L2",metric="sector_log_relative_MSE",
                  skill=g["tests"]["C"]["skill"],n=g["n"],outcome=g["status"],path="r670/results.json"))
        elif n==592:
            g=read("r592/results.json")
            ledger.append(dict(id="US-COMPONENTS-RCON",asset="RCON",stage="L2",metric="turn_Brier_vs_F",
                 skill=g["tests"]["F"]["skill"],n=g["n"],outcome=g["status"],path="r592/results.json"))
        elif n==542:
            for key,g in read("r542/results.json").items():
                ledger.append(dict(id="US-CURVATURE-"+key,asset=key.split("-")[1],stage="L2",
                    metric="next_week_log_rms_MSE" if key.startswith("risk") else "weekly_risk_change_Brier",
                    skill=g["tests"]["C"]["skill"],n=g["n"],outcome=g["status"],path="r542/results.json"))
        elif n==526:
            g=read("r526/results.json")
            for k,count in [("industrial",g["industry"]),("credit_assets",g["n"])]:
                ledger.append(dict(id="CREDIT-RELEASE-"+k,asset=k,stage="L2",metric="matched_event_support",
                     skill=None,n=count,outcome=g["status"],path="r526/results.json"))
        elif n==491:
            g=read("r491/results.json")
            ledger.append(dict(id="US-YOY-DIRECTION",asset="PCPIX",stage="L2",metric="yoy_direction_Brier",
                 skill=g["tests"]["C"]["skill"],n=g["n"],outcome=g["status"],path="r491/results.json"))
        elif n==484:
            for k,r in read("r484/results.json").items():
                ledger.append(dict(id="US-ROLL-CALIBRATION-"+k,asset="US_REAL_GDP",stage="L2",metric="Brier_vs_raw",
                     skill=r["tests"]["S"]["skill"],n=r["n"],outcome=r["status"],path="r484/results.json"))
        elif n==478:
            g=read("r478/results.json")
            ledger.append(dict(id="US-CURVE-DIRECT",asset="FEDFUNDS",stage="L2",metric="6m_MSE_vs_C",
                 skill=g["tests"]["C"]["skill"],n=g["n"],outcome=g["status"],path="r478/results.json"))
        elif n in (456,457):
            for key,r in read(f"r{n}/results.json").items():
                name=("US-ROLL-CARRY-" if n==457 else "US-PATH-DISTRIBUTION-")+key
                ledger.append(dict(id=name,asset="US_"+key[0],stage="L2",metric="turn_Brier_vs_F" if n==457 else "turn_Brier_vs_C",
                    skill=r["tests"]["F" if n==457 else "C"]["skill"],n=r["n"],outcome=r["status"],path=f"r{n}/results.json"))
        elif n==451:
            for name,r in read("r451/results.json").items():
                ledger.append(dict(id="US-SPF-WIDTH-"+name,asset="US_"+name,stage="L2",metric="survey_error_log_magnitude_MSE",
                    skill=r["tests"]["C"]["skill"],n=r["n"],outcome=r["status"],path="r451/results.json"))
        elif n in (430,431):
            for name,r in read(f"r{n}/results.json").items():
                ledger.append(dict(id=("US-SPF-DIRECT-" if n==430 else "US-SPF-PATH-")+name,asset="US_"+name[0],
                    stage="L2",skill=r["tests"]["C"]["skill"],metric="first_release_MSE" if n==430 else "turn_Brier",
                    n=r["n"],outcome=r["status"],path=f"r{n}/results.json"))
        elif n==389:
            r=read("r389/results.json")
            for key in ["scale","Down","B","DG","BG"]:
                ledger.append(dict(id="INDUSTRY-BARRIER-"+key,asset="SOXS",stage="L2",skill=r["tests"][key+("_42" if key=="scale" else "_28")]["skill"],
                    n=r["scale_n"] if key=="scale" else r["n"],metric="log_21d_vol_MSE" if key=="scale" else "Brier_half_mix",outcome=r["status"],path="r389/results.json"))
        elif n in (378,382):
            r=read(f"r{n}/results.json")
            ledger.append(dict(id="MINUTES-CLOCK" if n==378 else "BEFORE-AFTER",asset="SOXS",stage="L2",skill=r["tests"]["C_28"]["skill"],
                n=r["n"],metric="NY1345_1415_log_range_MSE" if n==378 else "Brier_time_update",outcome=r["status"],path=f"r{n}/results.json"))
        elif n==347:
            for k,r in read("r347/results.json").items():
                ledger.append(dict(id="ANNOUNCEMENT-SHARE-"+k,asset=k,stage="L2",skill=r["tests"]["C_28"]["skill"],
                    n=r["n"],metric="20UTC_log_variance_share_MSE",outcome=r["status"],path="r347/results.json"))
        elif n==330:
            r=read("r330/results.json")
            ledger.append(dict(id="OPEN-DISPERSION",asset="SOXS",stage="L2",skill=r["tests"]["C_28"]["skill"],
                n=r["n"],metric="open_positive_MSE",outcome=r["status"],path="r330/results.json"))
        elif n==326:
            for key,r in read("r326/results.json").items():
                ledger.append(dict(id="NEWS-COMOVE-"+key,asset=key,stage="L2",skill=r["tests"]["C_28"]["skill"],
                    n=r["n"],metric="Brier_opposite_SOXS",outcome=r["status"],path="r326/results.json"))
        elif n==309:
            for key,r in read("r309/results.json").items():
                ledger.append(dict(id="BLS-ADVANCE-"+key,asset=key,stage="L2",skill=r["tests"]["C_28"]["skill"],
                    n=r["n"],metric="NY0815_0845_log_range_MSE",outcome=r["status"],path="r309/results.json"))
        elif n==301:
            for key,r in read("r301/results.json").items():
                ledger.append(dict(id="MEETING-PRE-"+key,asset=key.split("-")[0],stage="L2",skill=r["tests"]["C_28"]["skill"],
                    n=r["n"],metric="NY_pre_event_log_range_MSE",outcome=r["status"],path="r301/results.json"))
        elif n==295:
            for k,r in read("r295/results.json").items():
                ledger.append(dict(id="MEETING-RANGE-"+k,asset=k,stage="L2",skill=r["tests"]["C_28"]["skill"],
                    n=r["n"],metric="NY1345_1530_log_range_MSE",outcome=r["status"],path="r295/results.json"))
        elif n==267:
            for key,r in read("r267/results.json").items():
                ledger.append(dict(id="CO-RISK-"+key,asset="BTCETHUSDT",stage="L2",skill=r["tests"]["C_28"]["skill"],
                   metric="Fisher_z_MSE" if key.startswith("z") else "log_relative_RV_MSE",
                   n=r["n"],outcome=r["status"],path="r267/results.json"))
        elif n==250:
            r=read("r250/results.json")
            ledger.append(dict(id="BASKET-FUND",asset="Z2ALTUSDT",stage="L2",skill=r["tests"]["C_28"]["skill"],
                metric="Brier_20UTC",n=r["n"],outcome=r["status"],path="r250/results.json"))
        elif n==240:
            r=read("r240/results.json")
            ledger.append(dict(id="INDUSTRY-FILING",asset="SOXS",stage="L2",skill=r["tests"]["C_5"]["skill"],
                metric="Brier_filing_days",n=r["n"],outcome=r["status"],path="r240/results.json"))
        elif n==235:
            r=read("r235/results.json")
            ledger.append(dict(id="SIZE-COUNT-ETH",asset="ETHUSDT",stage="L2",skill=r["tests"]["Cx_4"]["skill"],
                metric="Brier",n=r["n"],outcome=r["status"],path="r235/results.json"))
        elif n==222:
            r=read("r222/results.json")
            ledger.append(dict(id="IV-30D-BTC",asset="BTCUSDT",stage="L2",skill=r["tests"]["C_log_MSE"]["skill"],
                metric="log_variance_MSE",n=r["n"],outcome=r["status"],path="r222/results.json"))
        elif n==211:
            r=read("r211/results.json")
            ledger.append(dict(id="SYNC-0900",asset="SOXS",stage="L2",skill=r["tests"]["C"]["skill"],
                metric="log_ratio_MSE",n=r["n"],outcome=r["status"],path="r211/results.json"))
        elif n==202:
            for asset,r in read("r202/results.json").items():
                ledger.append(dict(id="RV-BLOCKS-"+asset,asset=asset,stage="L2",skill=r["tests"]["C"]["skill"],
                    metric="next_day_log_RV_MSE",n=r["n"],outcome=r["status"],path="r202/results.json"))
        elif n==180:
            r=read("r180/results.json")
            ledger.append(dict(id="FIRST-DAY-POOL",asset="SOXS",stage="L2",skill=r["tests"]["C"]["skill"],
                metric="Brier_first_day",n=r["n"],outcome=r["status"],path="r180/results.json"))
        elif n==160:
            for asset,r in read("r160/results.json").items():
                ledger.append(dict(id="WEEK-RANGE-VENUE-"+asset,asset=asset,stage="L2",skill=r["tests"]["C"]["skill"],
                    metric="USD_log_range_MSE",n=r["n"],outcome=r["status"],path="r160/results.json"))
        elif n==147:
            for asset,r in read("r147/results.json").items():
                ledger.append(dict(id="QUOTE-VOLUME-"+asset,asset=asset,stage="L2",skill=r["tests"]["C"]["skill"],
                    metric="log_range_MSE",n=r["n"],outcome=r["status"],path="r147/results.json"))
        elif n==131:
            r=read("r131/results.json")
            ledger.append(dict(id="COT-ETH",asset="ETHUSDT",stage="L2",skill=r["skill"],
                metric="Brier",n=r["n"],outcome=r["status"],path="r131/results.json"))
        elif n==126:
            r=read("r126/results.json")
            ledger.append(dict(id="ORIGINAL-PRE-SOXS",asset="SOXS",stage="L2",skill=r["tests"]["C"]["skill"],
                metric="Brier_time_update",n=r["n"],outcome=r["status"],path="r126/results.json"))
        elif n==119:
            r=read("r119/results.json")
            ledger.append(dict(id="STRUCTURAL-L",asset="SOXS",stage="L2",skill=r["tests"]["SG"]["skill"],
                metric="MAE_vs_SG",n=r["n"],outcome=r["status"],path="r119/results.json"))
        elif n==102:
            r=read("r102/results.json")
            ledger.append(dict(id="PRE-UPDATE-SOXS",asset="SOXS",stage="L2",skill=r["tests"]["B"]["skill"],
                metric="Brier_time_update",n=r["n"],outcome=r["status"],path="r102/results.json"))
        elif n==86:
            for asset,r in read("r86/results.json").items():
                ledger.append(dict(id="SHAPE-EW-"+asset,asset=asset,stage="L2",skill=r["skill"],
                    metric="Brier",n=r["n"],outcome=r["status"],path="r86/results.json"))
        elif n==75:
            r=read("r75/receipt.json")
            ledger.append(dict(id="WEEK-DIRECT",stage="FORWARD_RECORD",n=r["rows"],origins=r["origins"],
                outcome=r["status"],path="r75/predictions.csv"))
        elif n==74:
            for age,r in read("r74/results.json").items():
                ledger.append(dict(id="LIVE-BARRIER-"+age,asset="SOXS",stage="L2",skill=r["tests"]["C"]["skill"],
                    metric="Brier_vs_original_distance",n=r["n"],outcome=r["status"],path="r74/results.json"))
        elif n==70:
            r=read("r70/results.json")
            ledger.append(dict(id="SOXS-RV15",asset="SOXS",stage="L2",skill=r["skill"],
                metric="Brier",n=r["n"],outcome=r["status"],path="r70/results.json"))
        elif n==63:
            r=read("r63/results.json")
            ledger.append(dict(id="DVOL-ETH",asset="ETHUSDT",stage="L2",skill=r["tests"]["C"]["skill"],
                metric="log_range_MSE_vs_weekday",n=r["n"],outcome=r["status"],path="r63/results.json"))
        elif n==54:
            for asset,r in read("r54/results.json").items():
                ledger.append(dict(id="CLOCK20-WEEKEND-"+asset,asset=asset,stage="L2",skill=r["tests"]["C"]["skill"],
                    metric="absolute_log_return_MSE",n=r["n"],outcome=r["status"],path="r54/results.json"))
        elif n==36:
            r=read("r36/results.json")
            ledger.append(dict(id="FOMC-DATE-SOXS",asset="SOXS",stage="L2",skill=r["tests"]["C"]["skill"],
                metric="log_range_MSE_vs_weekday",n=r["n"],outcome=r["status"],path="r36/results.json"))
        elif n==33:
            for asset,r in read("r33/results.json").items():
                ledger.append(dict(id="DOW-TRANSFER-"+asset[:-4],asset=asset,stage="L2",skill=r["tests"]["C"]["skill"],
                    metric="log_range_MSE_vs_weekend",n=r["n"],outcome=r["status"],path="r33/results.json"))
        elif n==30:
            for asset,r in read("r30/results.json").items():
                ledger.append(dict(id="WEEK-RANGE-"+asset[:-4],asset=asset,stage="L2",skill=r["C_skill"],metric="log_range_MSE",
                    n=r["n"],outcome=r["status"],path="r30/results.json"))
        elif n==23:
            r=read("r23/results.json")
            ledger.append(dict(id="FEE-CONDITIONAL",asset="ETHUSDT",stage="L2",skill=r["comparisons"]["EWMA"]["skill"],
                n=r["n"],outcome=r["status"],path="r23/results.json"))
        else:
            ledger.append(dict(id=folder+"-audit",stage="OBSERVATIONAL",outcome="DESCRIPTIVE",path=folder+"/state.md"))
    return ledger
if __name__=="__main__":
    put("ledger.json",extend(read("ledger.json")[:29]))
