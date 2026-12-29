#include "routines.h"
#include <stdlib.h>
/* These functions are compiled in a separate translation unit with no TLS
 * runtime definition. The callee creates its own frame on entry. */
idiom_rabi_status consume_pair(idiom_rabi_frame caller, idiom_rabi_owner a, idiom_rabi_owner b, int fail) {
    const idiom_rabi_type types[]={FILE_TYPE,FILE_TYPE};
    const idiom_rabi_arg args[]={{a,FILE_TYPE},{b,FILE_TYPE}};
    idiom_rabi_frame f;
    idiom_rabi_status s=idiom_rabi_enter(caller,args,2,types,2,&f);
    if(s!=IDIOM_RABI_OK) return s;
    if(fail) idiom_rabi_raise("CallFailure","after commit");
    return idiom_rabi_finish(f);
}
idiom_rabi_status relay(idiom_rabi_frame caller, idiom_rabi_owner a, size_t result,unsigned depth,idiom_rabi_owner *out) {
    const idiom_rabi_type types[]={FILE_TYPE};
    const idiom_rabi_arg args[]={{a,FILE_TYPE}};
    idiom_rabi_frame f; idiom_rabi_owner local;
    idiom_rabi_status s=idiom_rabi_enter(caller,args,1,types,1,&f);
    if(s!=IDIOM_RABI_OK) return s;
    if(idiom_rabi_get(f,0,FILE_TYPE,&local)!=IDIOM_RABI_OK) abort();
    if(depth) {
        s=relay(f,local,0,depth-1,&local);
        if(s!=IDIOM_RABI_OK) idiom_rabi_raise("CallFailure","recursive call failed");
    }
    s=idiom_rabi_return(local,FILE_TYPE,caller,result,out);
    if(s!=IDIOM_RABI_OK) idiom_rabi_raise("CallFailure","result publication failed");
    return s;
}

idiom_rabi_status factory(idiom_rabi_frame caller,size_t result,void *payload,idiom_rabi_disposer disposer,idiom_rabi_owner *out) {
    const idiom_rabi_type types[]={FILE_TYPE};
    idiom_rabi_frame f; idiom_rabi_owner local;
    idiom_rabi_status s=idiom_rabi_enter(caller,NULL,0,types,1,&f);
    if(s!=IDIOM_RABI_OK) return s;
    if(idiom_rabi_adopt(f,0,FILE_TYPE,payload,disposer,&local)!=IDIOM_RABI_OK) abort();
    s=idiom_rabi_return(local,FILE_TYPE,caller,result,out);
    if(s!=IDIOM_RABI_OK) idiom_rabi_raise("CallFailure","factory publication failed");
    return s;
}
