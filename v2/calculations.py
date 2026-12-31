"""A closed, non-executable numeric vocabulary for teaching panels."""
from decimal import Decimal, localcontext
import ast
import re

IDENT=r"[a-zA-Z][a-zA-Z0-9_]{0,20}"
NUMBER=r"(?:[0-9][0-9_]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]{1,2})?"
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
    if not arithmetic and not result:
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
    def expression(node, source):
        if isinstance(node, ast.Constant) and type(node.value) in (int,float):
            token=ast.get_source_segment(source,node)
            if not re.fullmatch(NUMBER,token):
                raise ValueError("Use an exact decimal number")
            return number(token)
        if isinstance(node,ast.Name):
            return operand(node.id)
        if isinstance(node,ast.UnaryOp) and isinstance(node.op,(ast.UAdd,ast.USub)):
            value=expression(node.operand,source)
            return -value if isinstance(node.op,ast.USub) else value
        if isinstance(node,ast.BinOp):
            operators={ast.Add:'+',ast.Sub:'-',ast.Mult:'*',ast.Div:'/'}
            op=operators.get(type(node.op))
            return calculate(expression(node.left,source),op,expression(node.right,source))
        if (isinstance(node,ast.Call) and isinstance(node.func,ast.Name)
                and node.func.id=='round' and len(node.args)==1 and not node.keywords):
            # Decimal preserves the exact displayed inputs. round uses ties to even.
            return Decimal(round(expression(node.args[0],source)))
        raise ValueError("Only decimal arithmetic, parentheses and round(value) are supported")
    with localcontext() as ctx:
        ctx.prec=40
        for line in lines:
            if line.strip()=="...":
                continue
            source=line.strip()
            try:
                nodes=ast.parse(source).body
            except SyntaxError as exc:
                raise ValueError("Use variable = arithmetic, with units only in the result") from exc
            if (len(nodes)!=1 or not isinstance(nodes[0],ast.Assign) or len(nodes[0].targets)!=1
                    or not isinstance(nodes[0].targets[0],ast.Name)
                    or not re.fullmatch(IDENT,nodes[0].targets[0].id)):
                raise ValueError("Use one named arithmetic assignment per line")
            value=expression(nodes[0].value,source)
            if abs(value)>Decimal("1e36") or abs(value)<Decimal("1e-36") and value:
                raise ValueError("Value outside the display range")
            env[nodes[0].targets[0].id]=value
        if not env:
            raise ValueError("Give at least one numeric assignment before the result")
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
