/* Freestanding ABI consumer. No host libc or cross sysroot required. */
#include "idiom_resource_abi.h"
_Static_assert(IDIOM_RABI_VERSION==4u, "resource contract version");
_Static_assert(sizeof(size_t)==8 && sizeof(void*)==8, "64 bit target");
_Static_assert(offsetof(idiom_rabi_owner,frame)==0, "frame");
_Static_assert(offsetof(idiom_rabi_owner,slot)==8, "slot");
_Static_assert(offsetof(idiom_rabi_owner,ticket)==16, "ticket");
_Static_assert(offsetof(idiom_rabi_owner,generation)==24, "generation");
_Static_assert(sizeof(idiom_rabi_owner)==32, "owner");
_Static_assert(sizeof(idiom_rabi_arg)==40, "argument");
_Static_assert(sizeof(idiom_rabi_loan)==40, "loan");
_Static_assert(sizeof(idiom_rabi_status)==4, "status");
idiom_rabi_status publish87(idiom_rabi_owner files[2],idiom_rabi_owner *dest[2],idiom_rabi_type family){
    const idiom_rabi_type types[2]={IDIOM_RABI_FILE_TYPE,family};
    return idiom_rabi_replace_group(files,dest,types,2);
}
idiom_rabi_status finish87(idiom_rabi_loan loan,idiom_rabi_type type){
    return idiom_rabi_end_loan(loan,type);
}
