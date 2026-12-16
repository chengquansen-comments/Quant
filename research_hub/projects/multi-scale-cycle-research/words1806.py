"""US-BEIGE-LEAD 1.0. Transparent directional mentions, not a sentiment model."""
import re,hashlib,html
from pathlib import Path
topics={
 "activity":r"activity|output|production|demand|consumption|spending|sales|orders|shipments|purchases",
 "jobs":r"employment|hiring|payrolls?|jobs|staffing|headcounts?",
 "prices":r"prices?|pricing|inflation|costs?",
 "loans":r"loans?|lending|borrowing|credit",
 "standards":r"standards?|underwriting|creditworthiness|credit\s+(?:conditions|terms|availability)|loan\s+terms"}
up=r"increas(?:e|ed|es|ing)|rose|ris(?:ing|e|es)|higher|pick(?:ed|ing)?\s+up|grew|grow(?:ing|s)?|expand(?:ed|ing|s)?|strengthen(?:ed|ing|s)?|improv(?:e|ed|ing|es)|gain(?:s|ed|ing)?|rebound(?:s|ed|ing)?|up"
down=r"decreas(?:e|ed|ing|es)|fell|fall(?:ing|s)?|lower|declin(?:e|ed|ing|es)|drop(?:ped|ping|s)?|contract(?:ed|ing|s)?|reduc(?:e|ed|ing|es)|weaken(?:ed|ing|s)?|deteriorat(?:e|ed|ing|es)|down"
flat=r"unchanged|flat|stable|steady|held\s+constant|little\s+changed"
tight=r"tight(?:er|en|ened|ening)|restrictive|stricter|stringent"
ease=r"eas(?:ed|ing|e)|loos(?:er|en|ened|ening)|relax(?:ed|ing|ation)"
future=r"anticipat\w*|forecast\w*|outlook|expect\w*|projected|projection\w*|likely|upcoming|future|planning|plans?|planned|would|will|ahead"
negative={"no","not","never","neither","without","hardly","barely","less"}
skip={"pace","rate","rates","pressure","pressures","speed","growth","slowing","slowdown","acceleration","decline","declines","risk","risks","difficulty"}
axes=list(topics)
def split_body(f):
    s=f.read_text(encoding="utf8")
    core=s[s.index("<main"):s.index("</main>")]
    def clean(u):return " ".join(html.unescape(re.sub("<[^>]+>"," ",u)).split())
    title=clean(re.search(r"(?si)<h1\b.*?>(.*?)</h1>",core)[1])
    paras=[clean(p) for p in re.findall(r"(?si)<p\b[^>]*>(.*?)</p>",core)]
    return title,paras
def slices(p):
    # Cover notes, authorship and editorial headings are removed before matching.
    if re.match(r"(?i)(?:note[:. ]*)?this report was prepared|^prepared by|information collected on or before",p):return []
    p=re.sub(r"^(?:Overall Economic Activity|Summary of Economic Activity|Labor Markets|Employment and Wages|Prices|Consumer Spending and Tourism)\s+(?=[A-Z])","",p)
    p=re.sub(r"\bU\.S\.","US",p)
    return [s for s in re.split(r"[.!?;]+\s+|\s+(?:but|whereas|while)\s+",p) if len(s)>10]
def matches(expr):
    # A two-token phrase has the index of its first token.
    return re.compile(r"\b(?:"+expr+r")\b")
compiled={k:matches(v) for k,v in topics.items()}
directions={k:[(1,matches(tight if k=="standards" else up)),(-1,matches(ease if k=="standards" else down)),
               (0,matches(flat))] for k in topics}
expectation=matches(future)
standard_words=matches(tight+"|"+ease+"|"+topics["standards"])
def classify(sentence):
    tokens=re.findall("[a-z]+",sentence.lower())
    plain=" ".join(tokens)
    anticipated=int(bool(expectation.search(plain)))
    def pos(m):return plain.count(" ",0,m.start())
    for k in axes:
        loc=[pos(m) for m in compiled[k].finditer(plain)]
        if k=="activity":loc=[i for i in loc if not (tokens[i]=="demand" and set(tokens[max(0,i-2):i+3])&{"loan","loans","credit","borrowing"})]
        if not loc:continue
        choices=[];flag="no_direction"
        for sign,pattern in directions[k]:
            for item in pattern.finditer(plain):
                j=pos(item)
                for i in loc:
                    d=abs(i-j)
                    if d>8:continue
                    if negative.intersection(tokens[max(0,j-3):j]):flag="negative";continue
                    between=tokens[min(i,j)+1:max(i,j)]
                    if set(tokens[max(0,i-4):i])&{"pace","growth","rate","acceleration","slowdown"} and i and tokens[i-1] in ("of","in","for"):
                        flag="pace";continue
                    if k!="standards" and (skip.intersection(between)|skip.intersection(tokens[max(0,j-1):j])):
                        flag="pace";continue
                    if k=="loans" and standard_words.search(plain):flag="supply";continue
                    if k=="standards" and ("availability" in tokens or "creditworthiness" in tokens):flag="availability";continue
                    if sign!=0 and tokens[j]=="up" and (j+1==len(tokens) or tokens[j+1]=="to"):flag="ambiguous";continue
                    if sign!=0 and tokens[j] in ("up","down") and j and tokens[j-1] in ("pick","picked","picking","slow","slowed","slowing"):
                        flag="phrasal";continue
                    choices.append((d,sign))
        best=min((d for d,_ in choices),default=None)
        signs={s for d,s in choices if d==best}
        if len(signs)==1:yield k,anticipated,signs.pop(),"matched"
        else:yield k,anticipated,None,"tie" if len(signs)>1 else flag
def selftest():
    examples=[("Sales rose slightly.","activity",0,1),("Employment did not increase.","jobs",0,None),
        ("Lending standards tightened.","standards",0,1),("Loan demand fell.","loans",0,-1),
        ("Consumer prices remained stable.","prices",0,0),("They expect orders to decline.","activity",1,-1),
        ("The pace of growth in sales declined.","activity",0,None),("Sales growth declined.","activity",0,None)]
    for text,k,f,s in examples:
        row=[x for x in classify(text) if x[0]==k]
        assert len(row)==1 and row[0][1:3]==(f,s)
if __name__=="__main__":selftest()
