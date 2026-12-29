import copy
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from idiom.e6_ownership import validate
from idiom.e6_resource_lowering import plan, emit_c99


def edge(to,kind='normal'): return dict(to=to,kind=kind)
def block(ops, *edges): return dict(ops=ops,edges=list(edges))
A=['r','a']; B=['r','b']; R=['r']

def graph(ops): return dict(leaves=[A,B],initial=[A,B],entry='start',blocks={'start':block(ops,edge('$return'))})

class Ownership(unittest.TestCase):
    def check(self, ops): return validate(graph(ops))
    def reject(self,ops):
        with self.assertRaises(ValueError): self.check(ops)
    def test_field_move(self): self.check([['move',A],['read',B],['init',A],['read',R]])
    def test_partial_move(self): self.reject([['move',A],['read',R]])
    def test_disjoint_exclusive(self): self.check([['borrow','x','exclusive',A,''],['borrow','y','exclusive',B,''],['loan_write','x',A],['loan_write','y',B],['end','y'],['end','x']])
    def test_shared_overlap(self): self.check([['borrow','x','shared',R,''],['borrow','y','shared',A,''],['read',R],['end','x'],['end','y']])
    def test_conflict(self): self.reject([['borrow','x','shared',R,''],['borrow','y','exclusive',A,'']])
    def test_owner_write_conflict(self): self.reject([['borrow','x','shared',A,''],['write',A]])
    def test_exclusive_owner_read(self): self.reject([['borrow','x','exclusive',A,''],['read',A]])
    def test_reborrow(self): self.check([['borrow','x','exclusive',R,''],['borrow','y','shared',A,'x'],['loan_write','x',B],['loan_read','y',A],['end','y'],['loan_write','x',A],['end','x']])
    def test_parent_frozen(self): self.reject([['borrow','x','exclusive',R,''],['borrow','y','shared',A,'x'],['loan_read','x',A]])
    def test_shared_to_exclusive(self): self.reject([['borrow','x','shared',R,''],['borrow','y','exclusive',A,'x']])
    def test_end_parent_first(self): self.reject([['borrow','x','exclusive',R,''],['borrow','y','shared',A,'x'],['end','x']])
    def test_escape(self): self.reject([['borrow','x','shared',A,'']])
    def test_unsupported(self): self.reject([['copy',R]])
    def test_unknown_field(self): self.reject([['read',['r','missing']]])
    def test_join(self):
        p=graph([]); p['blocks']={'start':block([],edge('left'),edge('right','exception')),'left':block([['move',A]],edge('join')),'right':block([],edge('join')),'join':block([],edge('$return'))}
        with self.assertRaisesRegex(ValueError,'inconsistent ownership join'): validate(p)
        p['blocks']['right']['ops']=[['move',A]]; self.assertEqual(validate(p)['exit_edges'],1)
    def test_loop(self):
        p=graph([]);p['blocks']['start']=block([['move',A],['init',A]],edge('start','loop'),edge('$return'));self.assertEqual(validate(p)['exit_edges'],1)
    def test_unreachable_unsupported_rejected(self):
        p=graph([]);p['blocks']['dead']=block([['copy',R]],edge('$return'))
        with self.assertRaises(ValueError): validate(p)


def rb(scope, ops, edges, acquire=None):return dict(scope=scope,ops=ops,edges=edges,acquire=acquire)
def resource_graph():
    return dict(types=['File','Lock'],slots={'file':dict(type='File',scope=[]),'moved':dict(type='File',scope=[]),'lock':dict(type='Lock',scope=['loop'])},entry='start',blocks={
        'start':rb([],[],[edge('transfer'),edge('$raise','exception')],'file'),
        'transfer':rb([],[['transfer','file','moved']],[edge('outer')]),
        'outer':rb([],[],[edge('enter')]),
        'enter':rb(['loop'],[],[edge('body'),edge('$raise','exception')],'lock'),
        'body':rb(['loop'],[['use','lock']],[edge('outer','loop'),edge('$return'),edge('$raise','exception')])})

HOST=r'''#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
static int active[3], mode, visits;
int e6_run(void);
int e6_acquire(int t, int s) { assert(!active[s]); printf("A%d ",s); if ((mode==3 && s==0)||(mode==4 && s==2)) return 0; active[s]=1; return 1; }
void e6_release(int t,int s) { assert(active[s]); active[s]=0; printf("R%d ",s); }
void e6_use(int t,int s) { assert(active[s]); printf("U%d ",s); }
void e6_transfer(int t,int s,int d) { assert(active[s]&&!active[d]); active[s]=0;active[d]=1; printf("T%d%d ",s,d); }
int e6_choose(int b,int n) { assert(n==3); if(mode==2 && visits++==0)return 0; return mode==1?2:1; }
int main(int argc,char **argv) { assert(argc==2);mode=atoi(argv[1]); int result=e6_run(); assert(!active[0]&&!active[1]&&!active[2]);printf("E%d\n",result);return 0; }
'''

class Resources(unittest.TestCase):
    def test_cleanup(self):
        p=plan(resource_graph()); self.assertEqual(p['edge_cleanup']['body',0],('lock',));self.assertEqual(p['edge_cleanup']['body',1],('lock','moved'));self.assertEqual(p['edge_cleanup']['enter',1],('moved',))
    def test_copy_rejected(self):
        p=resource_graph(); p['blocks']['transfer']['ops']=[['copy','file','moved']]
        with self.assertRaises(ValueError):plan(p)
    def test_nominal_mismatch(self):
        p=resource_graph();p['slots']['moved']['type']='Lock'
        with self.assertRaises(ValueError):plan(p)
    def test_use_after_transfer(self):
        p=resource_graph();p['blocks']['transfer']['ops'].append(['use','file'])
        with self.assertRaises(ValueError):plan(p)
    def test_inconsistent_join(self):
        p=resource_graph();p['blocks']['body']['edges'][0]=edge('start','loop')
        with self.assertRaises(ValueError):plan(p)
    def test_no_implicit_exit(self):
        p=resource_graph();p['blocks']['body']['edges']=[]
        with self.assertRaises(ValueError):plan(p)
    def test_real_linux_fds(self):
        host = r'''#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <unistd.h>
static int fd[3] = {-1,-1,-1}, closed[8], count;
int e6_run(void);
int e6_acquire(int t,int s) { (void)t; assert(fd[s]==-1); fd[s]=open("/dev/null",O_RDONLY); return fd[s]>=0; }
void e6_release(int t,int s) { (void)t; assert(fd[s]>=0); closed[count++]=fd[s]; assert(close(fd[s])==0); fd[s]=-1; }
void e6_use(int t,int s) { (void)t; assert(fcntl(fd[s],F_GETFD)!=-1); }
void e6_transfer(int t,int s,int d) { (void)t; assert(fd[s]>=0 && fd[d]==-1); fd[d]=fd[s];fd[s]=-1; }
int e6_choose(int b,int n) { (void)b;(void)n;return 2; }
int main(void) { assert(e6_run()==1);assert(count==2); for(int i=0;i<3;i++)assert(fd[i]==-1);for(int i=0;i<count;i++){errno=0;assert(fcntl(closed[i],F_GETFD)==-1 && errno==EBADF);}return 0; }
'''
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'generated.c').write_text(emit_c99(resource_graph()));(d/'host.c').write_text(host)
            for cc in ['gcc','clang']:
                subprocess.run([cc,'-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-O2',str(d/'generated.c'),str(d/'host.c'),'-o',str(d/'run')],check=True)
                subprocess.run([str(d/'run')],check=True)
    def test_c99_execution(self):
        expected=['A0 T01 A2 U2 R2 R1 E0','A0 T01 A2 U2 R2 R1 E1','A0 T01 A2 U2 R2 A2 U2 R2 R1 E0','A0 E1','A0 T01 A2 R1 E1']
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'generated.c').write_text(emit_c99(resource_graph()));(d/'host.c').write_text(HOST)
            for cc in ['gcc','clang']:
                self.assertIsNotNone(shutil.which(cc))
                for opt in ['-O0','-O2']:
                    subprocess.run([cc,'-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-parameter',opt,str(d/'generated.c'),str(d/'host.c'),'-o',str(d/'run')],check=True)
                    for i,e in enumerate(expected):
                        with self.subTest(cc=cc,opt=opt,mode=i):self.assertEqual(subprocess.check_output([str(d/'run'),str(i)],text=True).strip(),e)

if __name__=='__main__':unittest.main(verbosity=2)
