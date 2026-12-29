#ifndef R34_CALLEE_H
#define R34_CALLEE_H
#include "idiom_resource_abi.h"
#define FILE_TYPE UINT64_C(9001)
#define OTHER_TYPE UINT64_C(9002)
/* Independently compiled C routine; not an IDIOM-emitted routine. */
idiom_rabi_status pair_result(idiom_rabi_frame caller, idiom_rabi_owner a,
    idiom_rabi_owner b, size_t destination, int mode, idiom_rabi_owner *out);
#endif
