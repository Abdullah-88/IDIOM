#!/usr/bin/env python3
"""Experimental source graph front end for single-message integer and integer-list producers."""
import argparse,os,re,subprocess,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
RT=ROOT/'bootstrap/user_runtime'
ENTRY='    routine main of type action implements\n        graph\n'
NAME=r'[A-Za-z][A-Za-z0-9_]*'
NODE=re.compile(rf'            start ({NAME}) as ({NAME})(?: after ({NAME}(?: and {NAME})*))?(?: when number of arguments at least ([0-9]{{1,6}}))?')
def require(ok,reason):
    if not ok:raise SystemExit(reason)
def parse(source):
    require(source.count(ENTRY)==1,'expected one task graph entry')
    prefix,body=source.split(ENTRY)
    nodes={}
    for line in body.splitlines():
        m=NODE.fullmatch(line)
        require(m,'invalid task declaration')
        worker,label,deps,minimum=m.groups()
        parents=deps.split(' and ') if deps else []
        require(label not in nodes and len(set(parents))==len(parents),'duplicate task or edge')
        nodes[label]=(worker,parents,int(minimum or 0))
    require(0<len(nodes)<=64,'requires 1 to 64 nodes')
    pending=set(nodes)
    while pending:
        ready={k for k in pending if set(nodes[k][1])<=nodes.keys()-pending}
        require(ready,'cycle or unknown dependency')
        pending-=ready
    for worker,parents,minimum in nodes.values():
        require(all(nodes[p][2]<=minimum for p in parents),'dependency may be absent')
    return prefix,nodes
def lower(exe,source,tmp):
    list_entry=ENTRY.replace('graph','graph of list of integer')
    lists=list_entry in source
    prefix,nodes=parse(source.replace(list_entry,ENTRY))
    normalized=prefix+ENTRY.replace('graph','tasks')+'            create queue of type channel of integer set to 1\n'
    if lists:normalized=normalized[:-len('integer set to 1\n')]+'list of integer set to 1\n'
    for label,(worker,_,_) in nodes.items():
        normalized+=f'            create {label} of type task handle set to start task {worker} taking queue\n'
    normalized+='            receive from queue\n'*len(nodes)
    src=tmp/'graph.idiom';src.write_text(normalized)
    c=tmp/'graph.c'
    subprocess.run([exe,'emit','--ownership-required',src,c],env=dict(os.environ,IDIOM_RUNTIME_DIR=str(RT)),check=True)
    code=c.read_text()
    prefix,sep,scope=code.partition('\nstatic int scope')
    require(sep and scope.count('\nstatic int scope')==0,'unsupported compiler output')
    ids=re.findall(r'(?m)^jobs\[(\d+)\]\.receiver=0;jobs\[\1\]\.count=1;jobs\[\1\]\.compute=worker(\d+);',scope)
    require([int(i) for i,_ in ids]==list(range(len(nodes))),'each worker must send one integer')
    prefix=prefix.replace('\nif(r61_stop(w))return;\n', '\nif(graph_stop(w))return;\n')
    before,sep,workers=prefix.partition('static void worker')
    require(sep,'missing worker definitions')
    out=before+f'#define GRAPH_LISTS {int(lists)}\n'+PRELUDE+sep+workers+'\n'+MAIN
    labels=list(nodes)
    for i,(_,parents,minimum) in enumerate(nodes.values()):
        mask=sum(1<<labels.index(p) for p in parents)
        out+=f'    if(argc-1 >= {minimum}){{ active|=UINT64_C(1)<<{i}; jobs[{i}].job.compute=worker{ids[i][1]}; deps[{i}]=UINT64_C({mask}); }}\n'
    return out+END
PRELUDE=r"""
#include "idiom_task_graph.h"
struct graph_job {struct e6c_job job; struct e6c_cancel_token *cancel;};
static bool graph_stop(struct e6c_job *w){
    return e6c_cancelled(((struct graph_job *)w)->cancel);
}
static bool execute_node(void *p,struct e6c_cancel_token *token){
    struct graph_job *g=p;
    g->cancel=token;
    if(graph_stop(&g->job))return false;
    g->job.compute(&g->job);
    return !g->job.queue->failed;
}
"""
MAIN=r"""
int main(int argc,char **argv){
    idiom_set_arguments(argc,argv);
    struct graph_job jobs[64]={0};
    struct e6c_channel channels[64];
    struct idiom_graph_node nodes[64];
    uint64_t active=0,deps[64]={0};
    size_t mapping[64]={0},count=0,initialized=0;
    int rc=1;
"""
END=r"""
    for(size_t i=0;i<64;i++)if(active&(UINT64_C(1)<<i))mapping[i]=count++;
    for(size_t i=0;i<64;i++)if(active&(UINT64_C(1)<<i)){
        size_t k=mapping[i];
        if(!e6c_channel_init(&channels[k],1))goto finish;
        initialized++;
        channels[k].lists=GRAPH_LISTS;
        jobs[i].job.queue=&channels[k];
        jobs[i].job.arguments=argc-1;
        uint64_t pred=0;
        for(size_t j=0;j<64;j++)if(deps[i]&(UINT64_C(1)<<j))pred|=UINT64_C(1)<<mapping[j];
        nodes[k]=(struct idiom_graph_node){pred,execute_node,&jobs[i]};
    }
    if(count&&!idiom_graph_run(nodes,count)){
        for(size_t i=0;i<count;i++)if(channels[i].issue)fprintf(stderr,"%s\n",channels[i].issue);
        goto finish;
    }
    for(size_t i=0;i<64;i++)if(active&(UINT64_C(1)<<i)){
        e6c_display(jobs[i].job.queue,jobs[i].job.values[0]);
        jobs[i].job.values[0]=0;
    }
    rc=0;
finish:
    if(GRAPH_LISTS)for(size_t i=0;i<64;i++)free((void *)(intptr_t)jobs[i].job.values[0]);
    while(initialized){
        initialized--;
        e6c_close(&channels[initialized]);e6c_channel_destroy(&channels[initialized]);
    }
    idiom_cleanup();return rc;
}
"""
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('compiler',type=Path)
    parser.add_argument('source',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    with tempfile.TemporaryDirectory(dir=args.output.parent) as folder:
        tmp=Path(folder)
        code=lower(args.compiler.resolve(),args.source.read_text(),tmp)
        c=tmp/'lowered.c';c.write_text(code)
        subprocess.run([os.getenv('IDIOM_CC','gcc'),'-std=c99','-pthread','-I',RT,c,'-o',tmp/'program'],check=True)
        os.link(tmp/'program',args.output)
