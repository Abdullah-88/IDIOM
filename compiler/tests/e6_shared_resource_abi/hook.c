/* Test-only provider replacing checked scalar Hook stubs at the object boundary.
 * Not a language FFI, nor compiler-emitted resource signatures. */
#include "idiom_shared_runtime.h"
#include "routines.h"
#include <assert.h>
#include <fcntl.h>
#include <unistd.h>
static idiom_rabi_frame root;
static idiom_rabi_owner a,b;
static unsigned drops, base;
static void drop(void *p) { int *fd=p; assert(close(*fd)==0); free(p); ++drops; }
static idiom_rabi_owner adopt(size_t slot) {
    int *fd=malloc(sizeof *fd); assert(fd); *fd=open("/dev/null",O_RDONLY); assert(*fd>=0);
    idiom_rabi_owner out; assert(idiom_rabi_adopt(root,slot,FILE_TYPE,fd,drop,&out)==IDIOM_RABI_OK); return out;
}
void idiom_e3d_export_4_Hook_startState(int64_t dummy) {
    (void)dummy; const idiom_rabi_type types[]={FILE_TYPE,FILE_TYPE,FILE_TYPE};
    assert(idiom_rabi_open(types,3,&root)==IDIOM_RABI_OK); base=drops; a=adopt(0); b=adopt(1);
}
void idiom_e3d_export_4_Hook_doTransfer(int64_t mode) {
    const idiom_rabi_arg args[]={{a,FILE_TYPE},{b,FILE_TYPE}};
    const idiom_rabi_type types[]={FILE_TYPE,FILE_TYPE};
    if(mode==0) idiom_rabi_raise("Hook::Fault","precommit");
    if(mode==1) {
        idiom_rabi_frame child;
        assert(idiom_rabi_enter(root,args,2,types,2,&child)==IDIOM_RABI_OK);
        idiom_rabi_raise("Hook::Fault","postcommit");
    }
    assert(mode==2); idiom_rabi_owner result;
    assert(relay(root,a,2,31,&result)==IDIOM_RABI_OK);
    assert(result.ticket==a.ticket); assert(result.frame==root); assert(result.slot==2);
}
void idiom_e3d_export_4_Hook_checkState(int64_t mode) {
    idiom_rabi_owner out;
    if(mode==0) {
        assert(drops==base);
        assert(idiom_rabi_get(root,0,FILE_TYPE,&out)==IDIOM_RABI_OK && out.ticket==a.ticket);
        assert(idiom_rabi_get(root,1,FILE_TYPE,&out)==IDIOM_RABI_OK && out.ticket==b.ticket);
    } else if(mode==1) {
        assert(drops==base+2);
        assert(idiom_rabi_get(root,0,FILE_TYPE,&out)==IDIOM_RABI_INVALID);
        assert(idiom_rabi_get(root,1,FILE_TYPE,&out)==IDIOM_RABI_INVALID);
    } else {
        assert(mode==2 && drops==base);
        assert(idiom_rabi_get(root,0,FILE_TYPE,&out)==IDIOM_RABI_INVALID);
        assert(idiom_rabi_get(root,1,FILE_TYPE,&out)==IDIOM_RABI_OK && out.ticket==b.ticket);
        assert(idiom_rabi_get(root,2,FILE_TYPE,&out)==IDIOM_RABI_OK && out.ticket==a.ticket);
    }
    assert(idiom_rabi_finish(root)==IDIOM_RABI_OK); assert(drops==base+2);
    printf("verified %" PRId64 "\n",mode);
}
