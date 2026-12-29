#include "callee.h"
#include <assert.h>
idiom_rabi_status pair_result(idiom_rabi_frame caller, idiom_rabi_owner a,
    idiom_rabi_owner b, size_t destination, int mode, idiom_rabi_owner *out) {
    const idiom_rabi_type types[]={FILE_TYPE,FILE_TYPE};
    const idiom_rabi_arg args[]={{a,FILE_TYPE},{b,FILE_TYPE}};
    idiom_rabi_frame child=0;
    idiom_rabi_owner local;
    idiom_rabi_status s=idiom_rabi_enter_result(caller,args,2,types,2,destination,FILE_TYPE,&child);
    if (s!=IDIOM_RABI_OK) return s;
    if (mode==1) idiom_rabi_raise("CallFailure","after commit");
    assert(idiom_rabi_get(child,0,FILE_TYPE,&local)==IDIOM_RABI_OK);
    if (mode==2) {
        idiom_rabi_owner untouched={0};
        assert(idiom_rabi_return(local,FILE_TYPE,caller,destination==0?1:0,&untouched)==IDIOM_RABI_INVALID);
        assert(!untouched.ticket);
        assert(idiom_rabi_get(child,0,FILE_TYPE,&local)==IDIOM_RABI_OK);
    }
    s=idiom_rabi_return(local,FILE_TYPE,caller,destination,out);
    if(s!=IDIOM_RABI_OK) idiom_rabi_raise("CallFailure","result publication failed");
    return s;
}
