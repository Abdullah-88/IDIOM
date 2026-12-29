"""Explicitly requalify only the eight historical stable-cell fixtures.

Their source literals and historical expected diagnostics are preserved in the
screen definitions, so exception_cells_compat can still recover them. Require
actual strict compilation and execution in each lane, never just acceptance.
"""
def storage_requalification(run, emitted, c, w, bootstrap, flags):
    if emitted != [0,'',''] or not c.is_file() or c.read_bytes()==b'KEEP\n':
        return False
    for cc,san in [('gcc',False),('clang',False),('clang',True)]:
        binary=w/(c.stem+'-requalified-'+cc+str(san))
        opts=[*flags,'-O1' if san else '-O2','-I',bootstrap/'user_runtime']
        if san: opts+=['-fsanitize=address,undefined','-fno-omit-frame-pointer','-no-pie']
        if run([cc,*opts,c,'-o',binary],w)!=[0,'',''] or run([binary],w)!=[0,'','']:
            return False
    return True
