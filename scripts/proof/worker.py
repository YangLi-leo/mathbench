import sys,ast,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
d=Path(sys.argv[1]).resolve()
from mathbench.tools import run_python
modules=set('math decimal fractions functools itertools operator collections random statistics mpmath numpy sympy sympy.matrices.normalforms sympy.polys.matrices sympy.polys.domains sympy.polys.matrices.normalforms time bisect heapq array pprint copy typing dataclasses sympy.ntheory sympy.ntheory.modular sympy.polys sympy.utilities.iterables'.split())
blocked=set('open exec eval compile globals vars locals input breakpoint getattr setattr delattr dir help memoryview import_module system popen environ load save loadtxt savetxt fromfile tofile memmap genfromtxt dump dumps savefig show write read spawn fork ctypes cdll os sys subprocess requests socket shutil Path environ walk builtins print_tree'.split())
def check(s):
    try:tree=ast.parse(s)
    except SyntaxError:return True
    for n in ast.walk(tree):
        if isinstance(n,ast.Import) and any(x.name not in modules for x in n.names):return False
        if isinstance(n,ast.ImportFrom) and (n.module not in modules or n.level):return False
        if isinstance(n,(ast.Name,ast.Attribute,ast.alias)):
            v=n.id if isinstance(n,ast.Name) else n.attr if isinstance(n,ast.Attribute) else n.name
            if v in blocked or (v.startswith('_') and v not in ('_','__name__') and isinstance(n,ast.Attribute)) or (v.startswith('__') and v!='__name__'):return False
        if isinstance(n,ast.Constant) and isinstance(n.value,str) and ('__import__' in n.value or '.__' in n.value):return False
    return True
while True:
    if (d/'done').exists():break
    for p in d.glob('*.py.txt'):
        name=p.name[:-7]
        dest=d/(name+'.out')
        if dest.exists():continue
        s=p.read_text(encoding='utf8')
        if not check(s):
            answer='Offline Python policy: only local mathematical computations are supported. File, network, system and dynamic code operations are unavailable.'
        else:
            answer=run_python(s,workdir=d/('work-'+name.split('-')[0]),timeout=300,max_output=20000)['text']
        tmp=d/(name+'.temp')
        tmp.write_text(answer,encoding='utf8')
        tmp.rename(dest)
    time.sleep(1)
