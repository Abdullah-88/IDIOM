"""Check cross-target object contracts. Does not link or execute the runtime."""
from pathlib import Path
import tempfile,subprocess as sp
root=Path(__file__).resolve().parents[2]
targets={'x86_64':62,'aarch64':183,'riscv64':243,'powerpc64':21,'loongarch64':258,'s390x':22,'mips64el':8,'sparc64':43,'powerpc64le':21,'mips64':8}
with tempfile.TemporaryDirectory() as tmp:
    for arch,machine in targets.items():
        unit=Path(tmp)/(arch+'.o')
        sp.run(['clang','--target='+arch+'-linux-gnu','-std=c11','-ffreestanding','-Wall','-Wextra','-Werror',
                '-I',root/'bootstrap/user_runtime','-c',root/'tests/r89/platform.c','-o',unit],check=True)
        header=unit.read_bytes()[:64]
        endian='big' if arch in ('powerpc64','s390x','sparc64','mips64') else 'little'
        assert header[:5]==b'\x7fELF\x02' and header[5]==(2 if endian=='big' else 1)
        assert int.from_bytes(header[18:20],endian)==machine
        symbols=sp.check_output(['readelf','-Ws',unit],text=True)
        for name in ('idiom_rabi_replace_group','idiom_rabi_end_loan'):
            assert any(' UND ' in line and line.endswith(' '+name) for line in symbols.splitlines())
        print('PASS',arch,endian,'ELF64 ABI layout, mixed publish and loan imports, compile only')
