/* Independently compiled provider, with no access to runtime internals. */
#include "idiom_resource_abi.h"
#include <assert.h>
#include <stdbool.h>
idiom_rabi_status managed_relay(idiom_rabi_frame parent, idiom_rabi_owner owner,
    bool exceptional, void (*safe_point)(void), idiom_rabi_owner *result) {
    const idiom_rabi_type types[]={17,17};
    const idiom_rabi_arg args[]={{owner,17}};
    idiom_rabi_frame child;
    idiom_rabi_status status=idiom_rabi_enter(parent,args,1,types,2,&child);
    if(status!=IDIOM_RABI_OK) return status; /* precommit only */
    idiom_rabi_owner received;
    assert(idiom_rabi_get(child,0,17,&received)==IDIOM_RABI_OK);
    safe_point();
    if(exceptional) idiom_rabi_raise("FileResourceFailure","ABI committed");
    status=idiom_rabi_return(received,17,parent,1,result);
    if(status!=IDIOM_RABI_OK) idiom_rabi_raise("FileResourceFailure","publication failed");
    return status;
}
