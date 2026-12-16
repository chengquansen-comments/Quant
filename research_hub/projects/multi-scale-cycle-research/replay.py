"""One manual, finite replay of the R18–1837 archive from cached materials. No scheduler."""
import argparse,hashlib,os,runpy,subprocess,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
LOCAL=Path("H:/Quant/data/local")
CALC=LOCAL/"data_center/.venv/Scripts/python.exe"
DEPS=LOCAL/"ai_all_weather/.deps"
JOBS={
    "18-38":"""industry18 drift19 revision20 signals21 conditional23 review23 participation24 phase27
        calendar28 opening29 validate30 review30 stress31 transfer33 review33 policy35 validate36 review36 preopen38""",
    "39-89":"""oi39 residual40 separate42 block43 quantile45 specific48 closure50 clock51 activity53
        validate54 review54 extend56 drift57 venues58 money60 options61 options62 validate63 review63
        spend64 relative65 sip67 anchor69 validate70 review70 cluster71 barrier73 validate74 review74
        forward75 test_score76 weeks78 weight79 coverage81 common83 audit84 shape85 validate86 review86 error87 state89""",
    "90-132":"""delivery90 basis92 blockspace94 venue95 segment96 half98 premarket99 morning101
        validate102 review102 attribute103 delay105 taiwan107 update109 stock111 shared113 comparator114
        foundry116 severity118 validate119 review119 ranking120 miss122 first123 survive125 validate126 review126
        distance127 overlap128 tff130 eth131 validate131 review131 weights132""",
    "133-187":"""clocks134 trace135 extension137 episodes138 clip140 odds142 flow144 counts146 validate147
        review147 fund149 diffusion151 composition153 cascade155 release158 transfer160 review160 outside161
        upper163 decompose164 fees166 skew168 lineage170 transmit172 minute173 continuous175 overnight177
        hazard179 validate180 review180 ranking181 evidence184 simulation185 credit187""",
    "188-218":"""survey188 survey189 money191 attribution193 extend194 session196 concentration197
        historical199 timing201 validate202 review202 gaps204 scope205 attention208 sync210 validate211
        review211 closing213 finra214 short215 facility216 positions218""",
    "219-235":"""impact219 implied221 validate222 review222 spot223 month225 phase226 partition228
        actions229 cash230 cash231 mix232 size233 validate235 review235""",
    "236-251":"""volume236 volume237 filing238 filing239 validate240 review240 gross241 pairs242 comparatives243
        event244 predict245 scope245 fund246 fund247 basket248 basket249 validate250 review250 train251""",
    "252-263":"""corp252 cluster253 windows254 mix255 shares256 rounding256 shares257 nav258 nav259
        dealer260 support261 award262 effects263""",
    "264-283":"""joint264 joint265 validate267 review267 precision267 stress268 effect269 spot270 parts271
        forward272 week273 test_score274 semi275 semi277 pair278 usd279 activity281 masked283""",
    "284-305":"""triangle284 triangle286 ticks287 policy289 separate291 meeting292 meeting294
        validate295 review295 new297 placebo298 exposure300 validate301 review301 counts302 expiry305""",
    "306-332":"""notices307 advance308 validate309 review309 extend311 issue312 test_score313 early315
        decompose316 rise318 check319 review319 match319 settle320 review320 audit320 issue321 all323
        same324 same325 validate326 review326 dispersion327 opening329 validate330 review330 shared331 gap332""",
    "333-352":"""paper333 compare335 rev336 season337 growth340 calendar341 daily343 bridge344 cancel346
        validate347 review347 baseline348 extra349 transfer350 replace352""",
    "353-372":"""clock355 epoch356 anchor356 length359 vintages362 revision363 contamination365 sources366
        now367 response368 axis370 precision372""",
    "373-384":"""validate373 review373 issue374 test_score375 minutes377 validate378 review378
        timing381 validate382 review382 clock384""",
    "385-410":"""scope385 barrier388 validate389 review389 scale392 extend393 outside395 vintage396 extreme398 proxy401 index404 review405 mapping405 earlier407 prior408 bias410""",
    "411-417":"macro413 cycle416 audit417",
    "418-432":"turn422 assets425 expect429 validate431 review431 pair431 md432",
    "433-451":"long436 month437 monthly441 asset443 dispersion449 account450 validate451 review451 pair451",
    "452-457":"path455 validate456 review456 pair456 validate457 review457 pair457",
    "458-470":"carry458 calibrate459 transfer462 match463 news470",
    "471-478":"curve475 asset477 validate478 review478 pair478",
    "479-484":"challenge483 validate484 review484 pair484",
    "485-491":"yoy490 validate491 review491 pair491",
    "492-497":"rates497 exposure496",
    "498-513":"stock506 sb513",
    "514-518":"sequence518",
    "519-527":"opportunity525 credit527 review526 pair526",
    "528-533":"profile533",
    "534-542":"weekly541 validate542 review542 pair542",
    "543-549":"china548 nov549",
    "550-557":"money557",
    "558-565":"dating565",
    "566-571":"clock571",
    "572-578":"term578 paired573",
    "579-583":"audit582",
    "584-592":"component591 validate592 review592 pair592",
    "593-600":"lead600",
    "601-607":"channels607",
    "608-615":"null612 coverage613 review615 pair615",
    "616-621":"euro621",
    "622-629":"bis629 status629",
    "630-636":"denom636",
    "637-655":"house_run637 labor650 verify655",
    "656-661":"news661",
    "662-670":"energy669 validate670 review670 pair670",
    "671-677":"industry677",
    "678-682":"revision682",
    "683-689":"profits689",
    "690-697":"action697",
    "698-703":"delay703",
    "704-710":"housing710",
    "711-717":"mortgage717",
    "718-718":"validate718 review718 pair718",
    "719-721":"scope721",
    "722-727":"fx722 fx727",
    "728-735":"vintages732 sectors735 snap735 check735",
    "736-741":"expect737 smooth738 tails741",
    "742-748":"quantity743 sequence748",
    "749-755":"long752 response755",
    "756-761":"bridge759 test760",
    "762-768":"timing764 timing767 validate768 review768 pair768",
    "769-775":"market770 transfer775",
    "776-782":"mbos776 revisions778 orders782",
    "783-789":"early783 before789",
    "790-796":"clock791 transmission796",
    "797-803":"now802 validate803 review803 pair803",
    "804-809":"evidence807 minimal808",
    "810-816":"factory810 prices816",
    "817-822":"calendar822",
    "scope822":"scope822",
    "823-837":"fuel824 fuel829 cross836 validate837 review837 pair837",
    "838-845":"dates842 risk845",
    "846-852":"cleveland848 benchmark852",
    "853-859":"drift855 post859",
    "860-867":"bank862 credit867",
    "868-873":"oil873",
    "874-881":"sce875 expect878 household881",
    "882-887":"foundry887",
    "888-893":"decompose891 market893",
    "894-901":"inventory896 trade900",
    "scope901":"scope901",
    "902-908":"sales905 sales908",
    "909-916":"persistence911 wait916",
    "917-923":"choices920 opportunity923",
    "924-931":"flow926 labor931",
    "932-938":"real934 rate938",
    "939-948":"split942 split948",
    "949-961":"release950 windows953 predict956 effects959 report960 validate961 review961 pair961 precision961",
    "962-969":"future964 macro969",
    "970-975":"segment975",
    "976-981":"long978 score981 validate981 review981 pair981",
    "982-987":"hazard983 hazard987",
    "988-992":"policy992",
    "993-997":"base997",
    "998-1002":"controls1002",
    "1003-1007":"archive1007",
    "1008-1014":"loans1010 loans1014",
    "1015-1020":"legacy1016 legacy1020",
    "1021-1032":"real1022 real1026 stages1029 compare1032",
    "1033-1033":"review1033 pair1033",
    "1034-1041":"books1034 jobs1037 predict1041",
    "1042-1047":"open1043 open1047",
    "1048-1053":"next1049 response1053",
    "1054-1059":"macro1055 jobs1059",
    "1060-1065":"validate1060 review1060 pair1060 bridge1062 bridge1065",
    "1066-1071":"clock1066 order1071",
    "1072-1078":"history1074 control1078",
    "1079-1084":"edge1084",
    "1085-1090":"validate1085 review1085 pair1085 control1088 roll1090",
    "1091-1096":"threshold1092 threshold1096",
    "1097-1099":"now1099",
    "scope1099":"scope1099",
    "1100-1102":"exact1102",
    "1103-1103":"preview1103",
    "1104-1115":"gates1107 intraday1111 intraday1115",
    "1116-1121":"grid1117 score1121",
    "1122-1122":"validate1122 review1122 pair1122",
    "1123-1127":"session1127",
    "1128-1134":"panel1129 cross1130 async1131 increment1134",
    "1135-1140":"fixed1135 refresh1140",
    "1141-1146":"market1142 market1146",
    "1147-1152":"timing1152",
    "1153-1158":"null1158",
    "1159-1164":"disjoint1160 disjoint1164",
    "1165-1170":"threshold1170",
    "1171-1176":"density1173 density1176",
    "1177-1183":"oil1178 oil1181 oil1183",
    "1184-1189":"terms1185 oil1189",
    "1190-1196":"project1193 forecast1196 tables1196",
    "1197-1203":"review1197 pair1197 timing1203",
    "1204-1209":"policy1209",
    "1210-1216":"policy1211 region1214 fx1216",
    "1217-1223":"euro1220 fx1223",
    "1224-1229":"events1225 events1229",
    "1230-1235":"chi1231 chi1235",
    "1236-1242":"breadth1238 breadth1242",
    "1243-1247":"chi1243 chi1247",
    "1248-1253":"activity1251 activity1253",
    "1254-1259":"implied1255 implied1259",
    "1260-1260":"validate1260 review1260 pair1260",
    "1261-1266":"daily1263 calendar1266",
    "scope1266":"scope1266",
    "1267-1272":"cycle1272",
    "1273-1278":"synthetic1278 financial1275 integrity1273 financial1278",
    "1279-1284":"shelter1280 shelter1281 shelter1284",
    "1285-1290":"first1286 price1290",
    "1291":"review1291 validate1291",
    "1292-1297":"reprice1293 reprice1297",
    "1298-1303":"distinct1299 distinct1302 distinct1303",
    "1304-1309":"quantities1305 quantities1309",
    "1310":"review1310 validate1310",
    "1311-1316":"banks1312 banks1316",
    "1317-1322":"consumer1318 consumer1322",
    "termdata":"terms_data tables1196",
    "cycles":"check_cycles",
    "scope1322":"scope1322",
    "1323-1324":"preview1324",
    "1325-1330":"rolling1326 rolling1330",
    "1331-1336":"clock1332 weekly1333 labels1333 weekly1334 weekly1336",
    "1337-1344":"rewrite1338 rewrite1339 rewrite1344",
    "1345-1345":"review1345 validate1345",
    "1346-1350":"credit1350",
    "1351-1354":"fixed1354",
    "1355-1360":"lead1357 lead1360",
    "1361":"review1361 validate1361",
    "1362-1365":"common1365 credit_guide",
    "1366-1373":"conditions1367 conditions1369 conditions1373 table1373",
    "1374-1374":"review1374 validate1374",
    "1375-1379":"waiting1379",
    "1380-1385":"sign1385",
    "1386-1390":"atl1386 atl1390 comments1389",
    "1391-1397":"stages1396 preview1397",
    "1398-1405":"assets1399 estimate1401 assess1405 bind1405 table1405",
    "1406-1408":"audit1408",
    "1409-1414":"gturn1411 gturn1414",
    "scope1414":"scope1414",
    "1415-1421":"first1420 review1421 validate1421",
    "1422-1427":"claims1425 claims1427",
    "1428-1435":"payroll1429 payroll1431 payroll1435",
    "1436-1443":"markets1437 markets1439 markets1443 table1443",
    "1444-1449":"insurance1449",
    "1450-1453":"refresh1453",
    "1454-1454":"scope1454",
    "1455-1459":"policy1459",
    "1460-1465":"transmit1465",
    "1466-1472":"reaction1468 policy1472 curve_table",
    "1473-1478":"events1475 events1478 bands1477",
    "1479-1479":"review1479 validate1479",
    "1480-1484":"policy1484",
    "1485-1490":"tables1487 eur1490",
    "1491-1496":"expect1496",
    "1497-1498":"review1497 validate1497 review1498 validate1498",
    "1499-1504":"europolicy1501 europolicy1504",
    "1505-1510":"eurofx1510",
    "1511-1511":"review1511 validate1511",
    "1512-1515":"calendar1515",
    "1516-1520":"notices1517 better1520",
    "1521-1521":"scope1521",
    "1522-1527":"ecb1523 fixed1527",
    "1528-1533":"fixed1533",
    "1534-1534":"review1534 validate1534",
    "1535-1540":"spf1537 spf1540",
    "1541-1545":"reference1545",
    "1546-1546":"review1546 validate1546",
    "1547-1553":"bounds1553",
    "1554-1554":"review1554 validate1554",
    "1555-1560":"episode1560",
    "1561-1561":"scope1561",
    "1562-1568":"rates1563 forecast1568",
    "1569-1569":"review1569 validate1569",
    "1570-1575":"timing1575",
    "1576-1581":"market1576 direct1581",
    "1582-1582":"review1582 validate1582",
    "1583-1589":"inventory1583 wedge1589",
    "1590-1595":"review1590 validate1590 bridge1595",
    "1596-1600":"revision1600",
    "1601-1608":"vintages1602 clock1605 score1608",
    "1609-1609":"review1609 validate1609",
    "1610-1610":"scope1610",
    "1611-1616":"energy1616",
    "1617-1622":"joint1622",
    "1623-1629":"markets1625 marketfit1626 marketcheck1629",
    "1630-1635":"hicp1630 cal1631 changes1635",
    "1636-1636":"review1636 validate1636",
    "1637-1641":"early1641",
    "1642-1642":"review1642 validate1642",
    "1643-1649":"quotes1645 compare1649",
    "1650-1650":"review1650 validate1650",
    "1651-1651":"scope1651",
    "1652-1658":"euro1654 euro1658",
    "1659-1664":"robust1664",
    "1665-1671":"news1667 matrix1671",
    "1672-1672":"repair1672 review1672 validate1672",
    "1673-1678":"assets1674 post1675 check1678",
    "1679-1679":"review1679 validate1679",
    "1680-1680":"scope1680",
    "1681-1681":"catalog1681 front1681",
    "1682-1687":"html1682 money1687",
    "1688-1693":"pdf1688 quantity1693",
    "1694-1694":"review1694 validate1694",
    "1695-1700":"pdf1695 long1700",
    "1701-1707":"quantities1707",
    "1708-1708":"review1708 validate1708",
    "1709-1715":"loss1715",
    "1716-1722":"base1720 audit1722",
    "1723-1725":"before1725",
    "1726-1729":"judge1729",
    "1730-1730":"review1730 validate1730",
    "1731-1733":"exact1733",
    "1734-1734":"scope1734",
    "1735-1741":"yield1738 curves1741",
    "1742-1742":"review1742 validate1742",
    "1743-1746":"resolution1746",
    "1747-1749":"audit1747 idx1748 snapshot1749",
    "1750-1754":"head1750 transmission1754",
    "1755-1761":"history1755 transmit1761",
    "1762-1762":"review1762 validate1762",
    "1763-1767":"mortgage1763 house1767",
    "1768-1768":"review1768 validate1768",
    "1769-1769":"scope1769",
    "1770-1776":"housing1776",
    "1777-1783":"gap1783",
    "1784-1784":"review1784 validate1784",
    "1785-1793":"production1787 price1793",
    "1794-1794":"review1794 validate1794",
    "1795-1801":"flash1797 pricing1801",
    "1802-1802":"review1802 validate1802",
    "1803-1803":"scope1803",
    "1804-1804":"clock1804",
    "1805-1806":"registry1805 words1806",
    "1807-1810":"parse1807 auditwords1807 beige1810",
    "1811-1816":"bblead1816",
    "1817-1817":"review1817 validate1817",
    "1818-1819":"vintages1819 matrix1819",
    "1820-1824":"reconcile1824 timing1824",
    "1825-1831":"days1826 support1827 cover1830 anchor1831 observe1829",
    "1832-1837":"growth1837",
    "verify":"reconcile knowledge_v2 catalog index_outputs verify test_score76"
}
SYSTEM=set("cover1830 review1768 mortgage1763 history1755 pdf1695 review1694 pdf1688 front1681 review1497 review1498 tables1487 early783 mbos776 review389 test_score375 review382 test_score313 review320 settle320 audit320 test_score274 review23 review70 review74 review86 review102 review119 review126 review131 review180 review235 review240 review250 verify test_score76 knowledge_v2 catalog index_outputs".split())
def tracked():
    data=subprocess.check_output(["git","ls-files","-z","--","."],cwd=HERE).decode().split("\0")
    return [f for f in data if f and not f.startswith(".local/")]
def digest(p):
    return hashlib.sha256(p.read_bytes().replace(b"\r\n",b"\n")).hexdigest()
def fingerprints():
    return {s:digest(HERE/s) for s in tracked()}
def preflight():
    for name in set(" ".join(JOBS.values()).split()):
        assert (HERE/(name+".py")).is_file(),name
    assert CALC.is_file() and DEPS.is_dir()
    for name in ["bars.csv","obs.csv","range.csv","soxs.csv","basket.csv","ebp.csv","BTC148.csv","ETH148.csv"]:
        assert (HERE/".local"/name).exists(),name
    for s in tracked():
        if s.endswith(".py"):
            compile((HERE/s).read_bytes(),s,"exec")
    assert not subprocess.check_output(["git","status","--porcelain","--untracked-files=no","--","."],cwd=HERE).strip(), "Resolve local tracked changes before regenerating evidence"
def execute(name):
    allowed=set(" ".join(JOBS.values()).split())
    if name not in allowed:
        raise ValueError("unknown step")
    def offline(event,args):
        if event in {"socket.connect","socket.getaddrinfo","socket.sendto"}:
            raise PermissionError("offline replay requires cached inputs")
    sys.addaudithook(offline)
    sys.argv=[name+".py"]
    runpy.run_path(str(HERE/(name+".py")),run_name="__main__")
def replay(blocks):
    preflight()
    before=fingerprints()
    root=HERE/".local"/"replay_logs"
    root.mkdir(exist_ok=True)
    for block in blocks:
        for name in JOBS[block].split():
            exe=sys.executable if name in SYSTEM else str(CALC)
            env=os.environ.copy()
            env.update(PYTHONUTF8="1",OPENBLAS_NUM_THREADS="1",PYTHONPATH=str(DEPS) if name in SYSTEM else "")
            log=root/(name+".log")
            print("running",block,name,flush=True)
            with log.open("w",encoding="utf8") as out:
                run=subprocess.run([exe,"-B",__file__,"--step",name],cwd=HERE,env=env,stdout=out,stderr=subprocess.STDOUT)
            if run.returncode:
                print(log.read_text(encoding="utf8",errors="replace")[-1400:])
                raise SystemExit(run.returncode)
    after=fingerprints()
    changed=[s for s in set(before)|set(after) if before.get(s)!=after.get(s)]
    if changed:
        raise RuntimeError("Reproduction differences: "+str(changed))
    print("OK",len(before),"tracked files unchanged after newline normalization")
if __name__=="__main__":
    os.chdir(HERE)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--step",help=argparse.SUPPRESS)
    parser.add_argument("--run",choices=list(JOBS)+["all"])
    opts=parser.parse_args()
    if opts.step:
        execute(opts.step)
    elif opts.run:
        replay(list(JOBS) if opts.run=="all" else [opts.run])
    else:
        for block,value in JOBS.items():
            print(block," ".join(value.split()))
