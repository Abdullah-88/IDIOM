#ifndef TEST_ROUTINES_H
#define TEST_ROUTINES_H
#include "idiom_resource_abi.h"
#define FILE_TYPE UINT64_C(1001)
#define OTHER_TYPE UINT64_C(1002)
idiom_rabi_status consume_pair(idiom_rabi_frame caller, idiom_rabi_owner a, idiom_rabi_owner b, int raise_after_entry);
idiom_rabi_status relay(idiom_rabi_frame caller, idiom_rabi_owner a, size_t result, unsigned depth, idiom_rabi_owner *out);
idiom_rabi_status factory(idiom_rabi_frame caller, size_t result, void *payload, idiom_rabi_disposer disposer, idiom_rabi_owner *out);
#endif
