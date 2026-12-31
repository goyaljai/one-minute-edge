"""A closed, non-executable numeric vocabulary for teaching panels."""
from decimal import Decimal, localcontext
import re

IDENT=r"[a-zA-Z][a-zA-Z0-9_]{0,20}"
NUMBER=r"(?:[0-9][0-9_]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]{1,2})?"
OPERAND=rf"(?:{NUMBER}|{IDENT})"
EXPRESSION=re.compile(rf"(?P<var>{IDENT})\s*=\s*(?P<a>{OPERAND})(?:\s*(?P<op>[*/+\-])\s*(?P<b>{OPERAND}))?")
READING=re.compile(rf"\s*(?P<number>{NUMBER})\s*(?P<unit>[%a-zA-Z ]*)\s*")
# One definition for SI and binary byte conversions. Decimal G is not Gi.
UNITS={"B":1,"KB":10**3,"MB":10**6,"GB":10**9,"TB":10**12,
       "KIB":2**10,"MIB":2**20,"GIB":2**30,"TIB":2**40}


def number(token):
    if "_" in token and not re.fullmatch(r"\d{1,3}(?:_\d{3})+(?:\.\d+)?",token):
        raise ValueError(f"Malformed thousands grouping in {token}. Use an exact number or scientific notation")
    return Decimal(token)


def calculate(a,op,b):
    if op=="/" and not b:
        raise ValueError("Cannot display a division by zero")
    if op not in ("*","/","+","-"):
        raise ValueError("Unsupported arithmetic operation")
    return {"*":lambda:a*b, "/":lambda:a/b, "+":lambda:a+b, "-":lambda:a-b}[op]()


def check_numeric(panel):
    """Verify fully numeric claims. Never run a Python/JS expression or a function call."""
    lines=panel["lines"]
    raw=panel["result"]
    result=READING.fullmatch(raw[0]) if len(raw)==1 else None
    arithmetic=any(re.search(r"[*/+\-]\s*(?:\d|[a-zA-Z])",line) for line in lines)
    if not arithmetic:
        return None
    if not result:
        if any(re.search(r"=\s*.*[*/+]\s*\d",ln) for ln in lines):
            raise ValueError("Numerical pseudocode needs a single checkable output value and unit")
        return None
    env={}
    unit=result["unit"].strip().upper().removeprefix("DECIMAL ")
    def operand(s):
        if s in env:
            return env[s]
        if re.fullmatch(NUMBER,s):
            return number(s)
        raise ValueError(f"Undefined arithmetic input {s}")
    with localcontext() as ctx:
        ctx.prec=40
        for line in lines:
            if line.strip()=="...":
                continue
            m=EXPRESSION.fullmatch(line.strip())
            if not m:
                raise ValueError("Use one simple arithmetic assignment per line, with explicit units")
            a=operand(m["a"])
            value=calculate(a,m["op"],operand(m["b"])) if m["op"] else a
            if abs(value)>Decimal("1e36") or abs(value)<Decimal("1e-36") and value:
                raise ValueError("Value outside the display range")
            env[m["var"]]=value
        claimed=number(result["number"])
        if value!=claimed:
            raise ValueError(f"Calculation gives {value:.10g}, displayed result is {claimed}")
        if "bytes" in env and unit in UNITS and env["bytes"]!=claimed*UNITS[unit]:
            raise ValueError("Byte count and result use different units")
        return value


def storage_panel(*, count, bits, unit, cue, label, claims, symbol="items"):
    """Derive packed byte size from any count and bit width. No invented overhead."""
    if (not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,11}",symbol)
            or symbol.casefold()=="bytes" or symbol.upper() in UNITS):
        raise ValueError("Give the counted items a short variable name distinct from units")
    if type(count)!=int or type(bits)!=int or not 0<count<=10**15 or not 0<bits<=128 or unit not in UNITS:
        raise ValueError("Invalid storage inputs")
    size=Decimal(count)*bits/8
    if size!=int(size):
        raise ValueError("Use a whole number of bytes")
    def exact(x):
        for i in (12,9,6,3):
            if x%10**i==0:
                return f"{x//10**i}e{i}"
        return str(x)
    out=size/UNITS[unit]
    shown=format(out.normalize(),"f")
    if "." not in shown:
        shown+=".0"
    lines=[f"{symbol} = {exact(count)}",f"bytes = {symbol} * {Decimal(bits)/8}",f"{unit} = bytes / {exact(UNITS[unit])}"]
    if any(len(line)>32 for line in lines):
        raise ValueError("Choose a shorter symbol or a scale that fits the code panel")
    panel=dict(language="pseudocode",lines=lines,resultLabel=label,result=[f"{shown} {unit}"],
               cue=cue,claimIds=claims,illustrative=True)
    check_numeric(panel)
    return panel
