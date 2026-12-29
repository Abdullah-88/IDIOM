/* Trusted C ABI test only: no claim of native source-level resource loans. */
#ifdef SHARED_ABI
#include "idiom_shared_runtime.h"
#else
#include "idiom_resource_abi_impl.h"
#endif
#include <assert.h>
#include <fcntl.h>
#include <unistd.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define T UINT64_C(0x752001)
static int drops, visits;
struct payload { int fd; };
static void drop(void *raw) { struct payload *p=raw; assert(close(p->fd)==0); ++drops; free(p); }
static void visit(void *raw, void *ctx) { (void)ctx; struct payload *p=raw; assert(fcntl(p->fd,F_GETFD)>=0); ++visits; }
int main(void) {
    unsigned scenarios, n;
    assert(scanf("%u",&scenarios)==1);
    unsigned count=0;
    for(unsigned k=0;k<scenarios;++k){
        assert(scanf("%u",&n)==1 && n<=128);
        idiom_rabi_frame frame; const idiom_rabi_type types[]={T,T};
        idiom_rabi_owner owners[2]; idiom_rabi_loan handles[128]; memset(handles,0,sizeof handles);
        drops=visits=0; assert(idiom_rabi_open(types,2,&frame)==IDIOM_RABI_OK);
        for(unsigned i=0;i<2;++i){ struct payload *p=malloc(sizeof *p); assert(p); p->fd=open("/dev/null",O_RDONLY); assert(p->fd>=0); assert(idiom_rabi_adopt(frame,i,T,p,drop,&owners[i])==IDIOM_RABI_OK); }
        for(unsigned j=0;j<n;++j){
            unsigned op,idx,dest,expected,edrops,evisits; assert(scanf("%u%u%u%u%u%u",&op,&idx,&dest,&expected,&edrops,&evisits)==6); assert(idx<128 && dest<128);
            idiom_rabi_status s=IDIOM_RABI_INVALID;
            idiom_rabi_loan tmp; memset(&tmp,0xA5,sizeof tmp); unsigned char before[sizeof tmp]; memcpy(before,&tmp,sizeof tmp);
            switch(op){
            case 0: assert(idx<2); s=idiom_rabi_borrow_exclusive(owners[idx],T,&tmp);break;
            case 1: s=idiom_rabi_reborrow_exclusive(handles[idx],T,&tmp);break;
            case 2: s=idiom_rabi_visit_exclusive(handles[idx],T,visit,NULL);break;
            case 3: s=idiom_rabi_end_loan(handles[idx],T);break;
            case 4: assert(idx<2); s=idiom_rabi_release(owners[idx],T);break;
            case 5: s=idiom_rabi_finish(frame);break;
            case 6: { assert(idx<2); idiom_rabi_frame child=UINT64_C(0xAA); idiom_rabi_arg a={owners[idx],T}; s=idiom_rabi_enter(frame,&a,1,types,1,&child); if(s==IDIOM_RABI_OK) assert(idiom_rabi_finish(child)==IDIOM_RABI_OK); else assert(child==UINT64_C(0xAA));break; }
            default: abort();
            }
            if(op<=1){if(s==IDIOM_RABI_OK) handles[dest]=tmp; else assert(memcmp(&tmp,before,sizeof tmp)==0);}
            if((unsigned)s!=expected||drops!=(int)edrops||visits!=(int)evisits){fprintf(stderr,"scenario=%u op=%u step=%u actual=%u drops=%d visits=%d expected=%u/%u/%u\n",k,op,j,(unsigned)s,drops,visits,expected,edrops,evisits);abort();}
            ++count;
        }
        assert(drops==2); idiom_gc_collect();
    }
    idiom_cleanup(); printf("PASS %u scenarios %u transitions\n",scenarios,count); return 0;
}
