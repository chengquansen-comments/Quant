"""ECB-BLS-NEXT 1.1. Independent extraction and replay from original ECB questionnaires."""
import csv
import hashlib
import html
import json
import re
from io import BytesIO
from pathlib import Path
from statistics import median

import numpy as np
import pdfplumber
import pypdfium2 as pdfium


ROOT = Path(__file__).resolve().parent
RAW = ROOT / ".local/eur1485"
NAMES = ("supplyB3", "demandB3", "supplyF3", "demandF3")
EXTRA = ("hold", "forecast", "median", "U", "zero", "adjusted", "blend")
SIGNS = str.maketrans({"‐":"-", "−":"-", "–":"-"})


def stamp(q):
    return f"{q//4}Q{1 + q%4}"


def quarter(s):
    year, season = map(int, s.split("Q"))
    return 4*year + season - 1


def index(name, sha):
    b = (ROOT/name).read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(b).hexdigest() != sha:
        raise ValueError(name)
    return {r["economic"]:r for r in csv.DictReader(b.decode("utf8").splitlines())}


def sources():
    reports = index("r1486/registry.csv", "8226adc4deb5d4092d9cab77c3ce8073e648d07b02349d771eb5b3d254c1fc95")
    annexes = index("r1487/annexes.csv", "44e410b208e0e703b666e5150d95575ccc1e34f23b6ee199492651ecff433d36")
    assert list(reports) == [stamp(q) for q in range(quarter("2003Q1"), quarter("2026Q3")+1)]
    assert set(annexes) == {k for k,v in reports.items() if v["kind"] == "html"}
    assert annexes["2022Q4"]["sha256"] == annexes["2023Q1"]["sha256"]
    for r in [*reports.values(),*annexes.values()]:
        path = RAW / r["file"]
        if r["status"] != "ok" or hashlib.sha256(path.read_bytes()).hexdigest() != r["sha256"]:
            raise ValueError(path.name)
        assert r["period"] == stamp(quarter(r["economic"])+1)
    return reports, annexes


def original_html(record):
    assert record["economic"] == "2022Q4" and record["listed"] == "2023-01-31"
    page = (RAW / record["file"]).read_text(encoding="utf8")
    text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]*>", " ", page)))
    credit = text.split("2.1.1 Credit standards for loans to enterprises",1)[1].split("2.1.2 ",1)[0]
    demand = text.split("2.1.4 Net demand for loans to enterprises",1)[1].split("2.2 ",1)[0]
    patterns = (
        (credit, r"fourth quarter of 2022.{0,360}?net percentage of banks of (-?\d+)%"),
        (demand, r"fourth quarter of 2022 \(net percentage of (-?\d+)%"),
        (credit, r"first quarter of 2023.{0,190}?credit standards for loans to firms.{0,100}?\((-?\d+)%\)"),
        (demand, r"first quarter of 2023.{0,150}?demand for loans to firms \(net percentage of (-?\d+)%\)"),
    )
    return [int(re.search(expr, body, re.I)[1]) for body, expr in patterns]


def spatial_row(raw, page_number):
    # Adjacent cells are sometimes concatenated by the PDF text stream.
    with pdfplumber.open(BytesIO(raw), pages=[page_number]) as book:
        page, = book.pages
        text = page.extract_text(x_tolerance=1, y_tolerance=2).translate(SIGNS)
    rows = []
    for line in text.splitlines():
        if re.fullmatch(r"Net percentage(?:\s+-?\d+){10}", line.strip()):
            rows.append(list(map(int, line.split()[2:])))
    assert len(rows) == 1, (page_number, rows)
    return rows[0]


def extract_pdf(record):
    economic = record["economic"]
    raw = (RAW / record["file"]).read_bytes()
    doc = pdfium.PdfDocument(raw)
    results = []
    column = 0 if economic in ("2003Q1","2003Q2") else 1
    current = ("Jan","Apr","Jul","Oct")[quarter(record["period"])%4]
    try:
        for page_number, page in enumerate(doc, 1):
            text = page.get_textpage().get_text_bounded().translate(SIGNS)
            for match in re.finditer(r"(?im)^\s*Net percentage[ \t]+([-\d][^\r\n]*)", text):
                before = text[:match.start()].splitlines()
                # Ten Total cells identify the paired enterprise segment. One original total is 102.
                if not before or not re.fullmatch(r"Total(?:\s+10[02]%?){10}", before[-1].strip()):
                    continue
                index = len(results)
                assert index < 4
                word = ("tightened","decreased","tighten","decreas")[index]
                assert re.search(word, " ".join(before[-8:]), re.I), (economic,index)
                months = re.findall(r"(?:Jan|Apr|Jul|Oct)", " ".join(before[-32:]), re.I)
                assert len(months) >= 2 and months[-2+column].title() == current, (economic,index,months)
                cells = re.findall(r"-?\d+", match[1])
                values = list(map(int,cells)) if len(cells) == 10 else spatial_row(raw, page_number)
                assert len(values) == 10 and max(map(abs,values)) <= 100
                results.append(values[column])
            if len(results) == 4:
                break
    finally:
        doc.close()
    assert len(results) == 4, (economic,results)
    return results


def inputs(reports, annexes):
    for quarter_id, r in reports.items():
        if quarter_id == "2022Q4":
            values = original_html(r)
        else:
            values = extract_pdf(annexes.get(quarter_id,r))
        yield dict(period=r["period"], **dict(zip(NAMES,values)))


def predict(source):
    points = []
    for i in range(3, len(source)-1):
        current, previous, following = source[i],source[i-1],source[i+1]
        if following["period"] > "2026Q3":
            break
        x = [current["demandB3"], previous["demandB3"], current["supplyB3"], previous["supplyB3"],
             previous["demandF3"], current["demandF3"]]
        med = median(r["demandB3"] for r in source[i-3:i+1])
        points.append((current["period"], following["period"], following["demandB3"], x, med))
    X = np.array([r[3] for r in points], dtype=float)
    y = np.array([r[2] for r in points], dtype=float)
    mature = [r[1] for r in points]
    for i,(q,next_q,truth,features,med) in enumerate(points):
        tr = [j for j, release in enumerate(mature) if release < q]
        if len(tr) < 24:
            continue
        assert len(tr)==i-1 and quarter(next_q)==quarter(q)+1 and quarter(mature[tr[-1]])==quarter(q)-1
        actual = y[tr]
        hold, forecast = features[0], features[-1]
        adjusted = forecast + float(np.mean(actual-X[tr,-1]))
        row = dict(origin=q, mature=next_q, last=mature[tr[-1]], n_train=len(tr), y=truth,
                   hold=hold, forecast=forecast, median=med, U=float(actual.mean()), zero=0,
                   adjusted=adjusted, blend=(hold+adjusted)/2)
        designs = dict(S=[0,1], C=list(range(5)), Sx=[0,1,5], Cx=list(range(6)))
        for k, cols in designs.items():
            x = X[tr][:,cols]
            mu,sd=x.mean(axis=0), x.std(axis=0)
            sd[sd<1e-12]=1
            a = np.vstack([(x-mu)/sd,2*np.eye(len(cols))])
            b = np.r_[actual-row["U"],np.zeros(len(cols))]
            coefficient=np.linalg.lstsq(a,b,rcond=None)[0]
            row[k]=float(row["U"]+(X[i,cols]-mu)/sd @ coefficient)
        yield row


def bootstrap(delta, length):
    n=len(delta)
    rng=np.random.default_rng(20261216)
    exceed=0
    for start in range(0,99999,2500):
        batch=min(2500,99999-start)
        draws=rng.integers(n,size=(batch,(n+length-1)//length))
        ix=(draws[:,:,None]+np.arange(length))%n
        means=delta[ix.reshape(batch,-1)[:,:n]].mean(axis=1)
        exceed+=int(np.count_nonzero(means>=2*delta.mean()))
    return (1+exceed)/100000


def tests(rows):
    for model in ("Sx","Cx"):
        candidate=np.abs([r[model]-r["y"] for r in rows])
        for ref in (model[0],*EXTRA):
            base=np.abs([r[ref]-r["y"] for r in rows])
            delta=base**2-candidate**2
            print(model,ref,"MSE and MAE gain",1-np.sum(candidate**2)/np.sum(base**2),1-candidate.mean()/base.mean())
            for block in (4,8):
                yield dict(model=model,ref=ref,block=block,n=len(rows),p=bootstrap(delta,block))


def write(directory, name, rows):
    folder = ROOT / directory
    folder.mkdir(exist_ok=True)
    with (folder/name).open("w", encoding="utf8", newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__=="__main__":
    source=list(inputs(*sources()))
    rows=list(predict(source))
    checks=list(tests(rows))
    print("Inputs, scores, tests, passed",len(source),len(rows),len(checks),sum(r["p"]*64<=.05 for r in checks))
    write("r1497","independent_inputs.csv",source)
    write("r1497","independent.csv",rows)
    write("r1497","independent_tests.csv",checks)
