#include "idiom_shared_runtime.h"
#include <assert.h>
static int drops;
static void dispose(void *ptr){(void)ptr;drops++;}
int main(void){
    idiom_rabi_type t[]={91,91,91};
    idiom_rabi_frame parent,child=0;
    idiom_rabi_owner a,b,v,w;
    int x=1,y=2;
    assert(!idiom_rabi_open(t,3,&parent));
    assert(!idiom_rabi_adopt(parent,0,91,&x,dispose,&a));
    assert(!idiom_rabi_adopt(parent,1,91,&y,dispose,&b));
    idiom_rabi_arg args[]={{a,91},{a,91}};
    assert(idiom_rabi_enter_modes(1,parent,args,2,t,3,2,91,&child)&&!child);
    args[1].owner=b;
    assert(idiom_rabi_enter_modes(1,parent,args,2,t,3,0,91,&child)&&!child);
    assert(idiom_rabi_enter_modes(4,parent,args,2,t,3,2,91,&child)&&!child);
    assert(!idiom_rabi_enter_modes(1,parent,args,2,t,3,2,91,&child));
    assert(!idiom_rabi_get(child,0,91,&v));
    assert(!idiom_rabi_get(child,1,91,&w));
    assert(idiom_rabi_release(v,91));
    assert(idiom_rabi_return(v,91,parent,2,&a));
    idiom_rabi_arg bad={v,91};
    idiom_rabi_frame next;
    assert(idiom_rabi_enter(child,&bad,1,t,3,&next));
    idiom_rabi_owner result;
    assert(!idiom_rabi_return(w,91,parent,2,&result));
    assert(!drops&&idiom_rabi_release(b,91)&&idiom_rabi_release(v,91));
    assert(!idiom_rabi_release(a,91));
    assert(!idiom_rabi_release(result,91));
    assert(!idiom_rabi_finish(parent)&&drops==2);
}
