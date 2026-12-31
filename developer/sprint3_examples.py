"""Independent, owner-supplied arithmetic examples. No source execution or imports from the project."""
import ast,operator,math
OPS={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv,
     ast.FloorDiv:operator.floordiv,ast.Mod:operator.mod}
def num(x):
    if type(x) not in (int,float) or not math.isfinite(x) or abs(x)>10**10:raise ValueError()
    return x
def examples(rows):
    if not isinstance(rows,list) or not 2<=len(rows)<=20:raise ValueError()
    seen=set()
    for row in rows:
        if not isinstance(row,list) or len(row)!=2 or not isinstance(row[0],list) or not 1<=len(row[0])<=6:raise ValueError()
        num(row[1]);key=tuple(map(num,row[0]))
        if key in seen:raise ValueError()
        seen.add(key)
def parse(src):
    tree=ast.parse(src)
    if len(tree.body)!=1 or not isinstance(tree.body[0],ast.FunctionDef):raise ValueError()
    f=tree.body[0];args=f.args
    if f.decorator_list or f.returns or f.type_params or args.defaults or args.kwonlyargs or args.posonlyargs or args.vararg or args.kwarg or any(a.annotation for a in args.args):raise ValueError()
    names=tuple(a.arg for a in args.args)
    if len(set(names))!=len(names) or len(f.body)!=1 or not isinstance(f.body[0],ast.Return) or len(list(ast.walk(f)))>60:raise ValueError()
    return (f.name,names),f.body[0].value
def calc(expr,env):
    if isinstance(expr,ast.Name):return env[expr.id]
    if isinstance(expr,ast.Constant):return num(expr.value)
    if isinstance(expr,ast.UnaryOp) and isinstance(expr.op,ast.USub):return -calc(expr.operand,env)
    if isinstance(expr,ast.BinOp) and type(expr.op) in OPS:
        return num(OPS[type(expr.op)](calc(expr.left,env),calc(expr.right,env)))
    raise ValueError()
def compare(before,after,rows):
    examples(rows)
    sig,old=parse(before)
    newsig,new=parse(after)
    if sig!=newsig:raise ValueError()
    def count(expr):
        passed=0
        for inputs,expected in rows:
            if len(inputs)!=len(sig[1]):raise ValueError()
            try:passed+=int(calc(expr,dict(zip(sig[1],inputs)))==expected)
            except ArithmeticError:pass
        return passed
    n=count(old);m=count(new)
    if n==len(rows) or m!=len(rows):raise ValueError('No independently confirmed repair')
    return f'Arithmetic examples matched {n}/{len(rows)} before and {m}/{len(rows)} after. AST only. Review required.'
