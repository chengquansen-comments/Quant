from pathlib import Path
import ast, inspect, json, sys, textwrap, hashlib
from types import SimpleNamespace
import numpy as np


# Export only closed functions and public rule constants. No research folders,
# live adapters, runtime state or private journal are shipped.
def emit_runtime(put, root):
    from tools.soxs_template import z8_ms275e_pipe, z8_ms275e_handoff as h, z8_jlr_net as model
    from tools.soxs_template import z8_jlv_ledger as ledger, z8_mta_policy as pol
    from tools.soxs_template import z8_ms157t_official as gear
    from tools.soxs_template.z3_short_lots import TABLE, g

    folder = root / "tools/soxs_template"

    def module(name, text):
        compile(text, name, "exec")
        put(f"tools/soxs_template/{name}.py", text.encode())

    def extract(name, wanted, pre="", post=""):
        src = (folder / (name + ".py")).read_text(encoding="utf-8-sig")
        lines = src.splitlines()
        selected = set(wanted.split())
        pieces = []
        for node in ast.parse(src).body:
            if isinstance(node, (ast.ClassDef, ast.FunctionDef)) and node.name in selected:
                start = min([node.lineno] + [d.lineno for d in node.decorator_list])
                pieces.append("\n".join(lines[start - 1 : node.end_lineno]))
                selected.remove(node.name)
        assert not selected, (name, selected)
        module(
            name, "from .runtime_common import *\n" + pre + "\n" + "\n\n".join(pieces) + "\n" + post + "\n"
        )

    module(
        "runtime_common",
        """import datetime as dt, json, math, inspect
from datetime import date, datetime, timedelta
from types import SimpleNamespace, FunctionType
from typing import NamedTuple
from decimal import Decimal as D
from hashlib import sha256
from dataclasses import dataclass, replace
from functools import lru_cache
from pathlib import Path
import numpy as np
"""
        + inspect.getsource(h.check)
        + inspect.getsource(h.canonical)
        + f"ASSETS={h.ASSETS!r}\nSIGN=np.array({h.SIGN.tolist()!r})\n",
    )
    # Lock the public XNYS calendar over the supported offline fixture window.
    cal = h.clock.model.x.PH.F.schedule("2024-01-01", "2032-01-09")
    module(
        "calendar_paper",
        """from .runtime_common import *
"""
        + "CAL="
        + repr(cal)
        + """
def schedule(begin,end):
    if begin<"2024-01-01" or end>"2032-01-09":raise ValueError("outside frozen calendar")
    return {d:x for d,x in CAL.items() if begin<=d<=end}
def sessions():return list(CAL)
"""
        + inspect.getsource(h.rv.account.jf.legacy.following)
        + inspect.getsource(h.clock.model.x.r.PH.CORE.utc_stamp),
    )
    extract(
        "z3_decision_clock",
        "times latest",
        """from . import calendar_paper as cal
FIRST="2026-12-24"
model=SimpleNamespace(x=SimpleNamespace(PH=SimpleNamespace(F=cal),r=SimpleNamespace(closes=cal.utc_stamp)),quotes=SimpleNamespace(datetime=datetime,UTC=dt.timezone.utc))""",
    )
    extract("z3_tier_guard", "stress", f"SEVERE=np.array({g.SEVERE.tolist()!r})")
    module(
        "z3_short_lots",
        "from . import z3_tier_guard as g\nimport numpy as np\nTABLE=[[np.array(k) for k in row] for row in "
        + repr([[np.asarray(x).tolist() for x in r] for r in TABLE])
        + "]\n",
    )
    extract("z8_jx43_guard", "live_room", "from .z3_short_lots import g,TABLE")
    extract("z8_jx124_engine", "pressures", "from .z3_short_lots import g,TABLE\nsize=100000.")
    extract("z8_jx140_budget", "stack stress", "from .z8_jx124_engine import pressures, g")
    extract("z8_jy_cyclefund", "blocks34 stress34", "from . import z8_jx140_budget as guard")
    extract("z8_coin_passive", "locally")
    extract("z8_cw05_risk", "risk", f"shock=np.array({model.stock.shock.tolist()!r})")
    module(
        "z8_jlr_net",
        "from . import z8_coin_passive as d,z8_jx140_budget as guard,z8_cw05_risk as stock\nfrom .z8_jy_cyclefund import blocks34\n",
    )
    extract("z8_ms109b_review", "risk_fn")
    extract("z8_mup_model", "credit transmission")
    extract("z8_msw_core_r1", "same")
    extract("z8_msz_capital", "Window demand request", "from .z8_msw_core_r1 import same")
    extract("z8_bzw31_ticket", "fresh_ticket")
    extract("z8_muk_model", "gap")
    extract("z8_muf_model", "gap")
    extract("z8_core_rights", "Leg priority_mask")
    extract(
        "z8_mta_policy",
        "RuleA",
        "from . import z8_msw_core_r1 as cap\n"
        + "\n".join(inspect.getsource(c) for c in reversed(pol.RuleA.mro()[1:-1])),
    )
    extract(
        "z8_mtd_model",
        "Model share priority book_mask exit_load",
        "from . import z8_core_rights as rights, z8_mta_policy as base",
    )
    extract(
        "z8_mte_model",
        "Proposal budget envelope changes compact approve",
        "from .z8_mtd_model import Model,share,book_mask,priority,exit_load,rights,base",
    )
    extract("z8_mtn_model", "Limit request", "from .z8_mte_model import budget as old")
    extract(
        "z8_mtq_model",
        "RuleQ full eligibility Budget",
        "from .z8_mtn_model import Limit,request\nEPS=1.e-10",
    )
    extract("z8_mtr_model", "LimitR", "from .z8_mtq_model import RuleQ")
    extract("z8_mts_model", "LimitS room", "from .z8_mtr_model import LimitR")
    extract("z8_mtk_rule", "Rule boost")
    extract("z8_ms157t_official", "gear", "from .z8_mtk_rule import Rule,boost\nMODEL=" + repr(gear.MODEL))
    extract(
        "z8_ms185em_kernel",
        "signals grant",
        "from .z8_mts_model import room,LimitS\nfrom .z8_mtq_model import Budget,full\nMODEL="
        + repr(h.parent.MODEL),
    )
    extract("z8_cw11_life", "weight")
    extract("z8_jyp06_review", "vector")
    # Keep the reference Gate.apply compilation and inherited initializer.
    module(
        "z8_jlc_ledger",
        "from .runtime_common import *\nclass Approval:\n"
        + textwrap.indent(textwrap.dedent(inspect.getsource(ledger.base7.Approval.__init__)), "    ")
        + textwrap.indent(textwrap.dedent(inspect.getsource(ledger.base7.Approval.apply)), "    "),
    )
    extract(
        "z8_jlv_ledger",
        "upper_allowed Shared bind_gate",
        "from . import z8_jlc_ledger as base7,z8_jx140_budget as guard\nfrom .z8_jy_cyclefund import stress34\ncoeff34="
        + repr(float(ledger.coeff34))
        + "\n"
        + inspect.getsource(ledger.only),
        "Gate=bind_gate()",
    )
    extract(
        "z8_ms185em_review",
        "close",
        "from .z8_ms157t_official import gear\nfrom .z8_jyp06_review import vector\nfrom .z8_ms109b_review import risk_fn\nSPEC="
        + repr(h.joint.SPEC),
    )
    members = "__enter__ step basket grant release recall protect".split()
    module(
        "z8_ms275e_pipe",
        "from .runtime_common import *\n"
        + inspect.getsource(sys.modules["tools.soxs_template.z8_ms275e_pipe"].tojson)
        + "class Session:\n"
        + "".join(
            textwrap.indent(
                textwrap.dedent(
                    inspect.getsource(getattr(sys.modules["tools.soxs_template.z8_ms275e_pipe"].Session, m))
                ),
                "    ",
            )
            for m in members
        ),
    )
    extract(
        "z8_ms275e_handoff",
        "stock validate_marks allocate",
        """from . import z3_decision_clock as clock, calendar_paper, z8_ms185em_kernel as parent, z8_ms185em_review as joint
from . import z8_mup_model as credit,z8_muk_model as transfer,z8_muf_model as pace,z8_msz_capital as cap,z8_bzw31_ticket as ticket
from .z8_ms109b_review import risk_fn
from .z8_jx43_guard import live_room
rv=SimpleNamespace(account=SimpleNamespace(jf=SimpleNamespace(legacy=calendar_paper)))
"""
        + f"DAY={h.DAY!r}\nREGISTRATION={h.REGISTRATION!r}\nID={h.ID!r}\nreg=binding=SimpleNamespace(ID={h.reg.ID!r})\n"
        + inspect.getsource(h.shared),
    )
    extract(
        "z8_ms275e_native_review",
        "calculate",
        "from . import z8_ms275e_handoff as h\nfrom .z8_ms275e_pipe import Session\nNS=SimpleNamespace",
    )
    extract(
        "z8_portfolio_review_inputs",
        "native_controller empty_start settle decision",
        "from . import z8_ms275e_handoff as h,z8_ms275e_native_review as native\nID='Z8.MS275E-flat-entry@0.1.0'",
    )
