#define _POSIX_C_SOURCE 200809L
#include "idiom_dns_async.h"
#include <assert.h>
#include <time.h>
int main(void){
    struct idiom_dns_request *r=NULL;
    assert(idiom_dns_begin(&r,"localhost","65536")==EINVAL);
    for(int i=0;i<100;i++){
        char name[]="localhost";
        assert(!idiom_dns_begin(&r,name,"80"));
        name[0]=0;
        if(i%2==0){idiom_dns_cancel(&r);assert(!r);continue;}
        int result=-1,rc;
        struct addrinfo *list=NULL;
        while((rc=idiom_dns_poll(&r,&list,&result))==EINPROGRESS)
            nanosleep(&(struct timespec){.tv_nsec=1000000},NULL);
        assert(!rc&&!r&&!result&&list);freeaddrinfo(list);
    }
}
