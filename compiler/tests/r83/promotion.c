#include "idiom_resource_abi_impl.h"
#include <assert.h>
static int fd83(idiom_rabi_owner o){return ((struct idiom_file_resource *)idiom_rabi_resolve(idiom_rabi_current(o.frame),o,IDIOM_RABI_FILE_TYPE)->payload)->fd;}
static int closed83(int fd){return fcntl(fd,F_GETFD)==-1 && errno==EBADF;}
static void attempt83(int commit){
    int ids[]={0,1,2};
    const idiom_rabi_type file=IDIOM_RABI_FILE_TYPE, types[]={file,file,file};
    idiom_rabi_frame parent,child;
    idiom_rabi_owner stable,view,candidate,other,got;
    assert(!idiom_rabi_open(types,3,&parent));
    assert(!idiom_rabi_file_open(parent,0,"/dev/null",&stable));ids[0]=fd83(stable);
    idiom_rabi_owner prior=stable;
    idiom_rabi_arg live[]={{stable,file}};
    assert(!idiom_rabi_enter_modes(1,parent,live,1,types,3,0,0,&child));
    assert(!idiom_rabi_get(child,0,file,&view));
    assert(!idiom_rabi_file_open(child,1,"/dev/null",&candidate));ids[1]=fd83(candidate);
    assert(!idiom_rabi_file_open(child,2,"/dev/null",&other));ids[2]=fd83(other);
    assert(idiom_rabi_replace83(view,&stable));
    idiom_rabi_owner invalid=stable;
    invalid.ticket++;
    assert(idiom_rabi_replace83(candidate,&invalid));
    invalid=candidate;
    invalid.ticket++;
    assert(idiom_rabi_replace83(invalid,&stable));
    idiom_rabi_loan loan;
    assert(!idiom_rabi_borrow_exclusive(candidate,file,&loan));
    assert(idiom_rabi_replace83(candidate,&stable));
    assert(!idiom_rabi_end_loan(loan,file));
    assert(!closed83(ids[0])&&!closed83(ids[1])&&!closed83(ids[2]));
    if(commit)assert(!idiom_rabi_replace83(candidate,&stable));
    else assert(!idiom_rabi_finish(child));
    assert(closed83(ids[0])==commit&&closed83(ids[1])==!commit&&closed83(ids[2])==1);
    assert(!idiom_rabi_get(parent,0,file,&got)&&got.ticket==stable.ticket);
    if(commit)assert(idiom_rabi_release(prior,file));
    assert(!idiom_rabi_finish(parent));
    for(int i=0;i<3;i++)assert(closed83(ids[i]));
}
int main(void){
    for(int i=0;i<1000;i++)attempt83(i%2);
    idiom_cleanup();
    puts("PASS 1000 promotion and rollback cycles with stale tickets, loans, views and descriptor closure");
}
