#include "idiom_resource_abi_impl.h"
#include <assert.h>
static int disposed;
static void drop(void *p) { ++disposed; free(p); }
static void visit(void *p,void *ctx) { *(int *)p+=*(int *)ctx; }
static void inspect(void *p,void *ctx) { assert(*(int *)p==*(int *)ctx); }
static void one(void) {
    idiom_rabi_frame f, callee; idiom_rabi_owner a,b;
    idiom_rabi_loan root,alias,child,leaf,extra;
    const idiom_rabi_type types[]={1,1};
    int *p=calloc(1,sizeof *p), *q=calloc(1,sizeof *q); assert(p&&q);
    assert(idiom_rabi_open(types,2,&f)==IDIOM_RABI_OK);
    assert(idiom_rabi_adopt(f,0,1,p,drop,&a)==IDIOM_RABI_OK);
    assert(idiom_rabi_adopt(f,1,1,q,drop,&b)==IDIOM_RABI_OK);
    assert(idiom_rabi_borrow_exclusive(a,1,&root)==IDIOM_RABI_OK); alias=root;
    assert(idiom_rabi_borrow_exclusive(a,1,&extra)==IDIOM_RABI_BUSY);
    assert(idiom_rabi_release(a,1)==IDIOM_RABI_BUSY);
    assert(idiom_rabi_finish(f)==IDIOM_RABI_BUSY);
    idiom_rabi_arg args[]={{b,1},{a,1}};
    assert(idiom_rabi_enter(f,args,2,types,2,&callee)==IDIOM_RABI_BUSY);
    assert(idiom_rabi_reborrow_exclusive(alias,1,&child)==IDIOM_RABI_OK);
    assert(idiom_rabi_visit_exclusive(root,1,visit,&(int){1})==IDIOM_RABI_INVALID);
    assert(idiom_rabi_end_loan(alias,1)==IDIOM_RABI_INVALID);
    assert(idiom_rabi_reborrow_exclusive(child,1,&leaf)==IDIOM_RABI_OK);
    assert(idiom_rabi_visit_exclusive(leaf,1,visit,&(int){7})==IDIOM_RABI_OK);
    assert(idiom_rabi_visit_exclusive(leaf,2,visit,&(int){1})==IDIOM_RABI_INVALID);
    assert(idiom_rabi_end_loan(leaf,1)==IDIOM_RABI_OK);
    assert(idiom_rabi_end_loan(leaf,1)==IDIOM_RABI_INVALID);
    assert(idiom_rabi_visit_exclusive(child,1,inspect,&(int){7})==IDIOM_RABI_OK);
    assert(idiom_rabi_end_loan(child,1)==IDIOM_RABI_OK);
    assert(idiom_rabi_visit_exclusive(alias,1,inspect,&(int){7})==IDIOM_RABI_OK);
    idiom_rabi_loan depth[IDIOM_RABI_MAX_REBORROWS]; depth[0]=root;
    for(size_t i=1;i<IDIOM_RABI_MAX_REBORROWS;++i) assert(idiom_rabi_reborrow_exclusive(depth[i-1],1,&depth[i])==IDIOM_RABI_OK);
    assert(idiom_rabi_reborrow_exclusive(depth[IDIOM_RABI_MAX_REBORROWS-1],1,&extra)==IDIOM_RABI_BUSY);
    for(size_t i=IDIOM_RABI_MAX_REBORROWS;i>0;--i) assert(idiom_rabi_end_loan(depth[i-1],1)==IDIOM_RABI_OK);
    assert(idiom_rabi_visit_exclusive(alias,1,inspect,&(int){7})==IDIOM_RABI_INVALID);
    assert(idiom_rabi_enter(f,args,2,types,2,&callee)==IDIOM_RABI_OK);
    assert(idiom_rabi_finish(callee)==IDIOM_RABI_OK);
    assert(idiom_rabi_release(a,1)==IDIOM_RABI_INVALID);
    assert(idiom_rabi_finish(f)==IDIOM_RABI_OK);
}
static void unwind(void) {
    const idiom_rabi_type types[]={1};
    idiom_issue_push();
    if(setjmp(*idiom_issue_env())==0) {
        idiom_rabi_frame f; idiom_rabi_owner owner; idiom_rabi_loan loan;
        int *p=calloc(1,sizeof *p);assert(p);
        assert(idiom_rabi_open(types,1,&f)==IDIOM_RABI_OK);
        assert(idiom_rabi_adopt(f,0,1,p,drop,&owner)==IDIOM_RABI_OK);
        assert(idiom_rabi_borrow_exclusive(owner,1,&loan)==IDIOM_RABI_OK);
        idiom_rabi_raise("Fault","loan scope unwind");
    }
    (void)idiom_issue_take("Fault"); idiom_gc_collect();
}
int main(void) {
    for(int i=0;i<200;++i){one();unwind();}
    assert(disposed==600);idiom_cleanup();puts("PASS: 400 exclusive-loan paths, 600 disposals");return 0;
}
