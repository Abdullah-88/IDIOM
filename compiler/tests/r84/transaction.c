#include "idiom_resource_abi_impl.h"
#include <assert.h>
static int fd83(idiom_rabi_owner o){return ((struct idiom_file_resource *)idiom_rabi_resolve(idiom_rabi_current(o.frame),o,IDIOM_RABI_FILE_TYPE)->payload)->fd;}
static int closed83(int fd){return fcntl(fd,F_GETFD)==-1 && errno==EBADF;}
static void transaction84(size_t n,bool commit){
    idiom_rabi_type types[64],file=IDIOM_RABI_FILE_TYPE;
    idiom_rabi_frame parent,child;
    idiom_rabi_owner old[32],prior[32],pending[32],*targets[32],got;
    idiom_rabi_arg args[32];
    int original[32],replacement[32];
    for(size_t i=0;i<64;i++)types[i]=file;
    assert(!idiom_rabi_open(types,n,&parent));
    for(size_t i=0;i<n;i++){
        assert(!idiom_rabi_file_open(parent,i,"/dev/zero",&old[i]));
        args[i]=(idiom_rabi_arg){old[i],file};
        prior[i]=old[i];targets[i]=&old[i];original[i]=fd83(old[i]);
    }
    assert(!idiom_rabi_enter_modes((UINT64_C(1)<<n)-1,parent,args,n,types,n*2,0,0,&child));
    for(size_t i=0;i<n;i++){
        assert(!idiom_rabi_file_open(child,n+i,"/dev/null",&pending[i]));
        replacement[i]=fd83(pending[i]);
    }
    size_t last=n-1;
    idiom_rabi_owner save=pending[last];
    pending[last].generation++;
    assert(idiom_rabi_replace84(pending,targets,n));
    pending[last]=pending[0];
    assert(idiom_rabi_replace84(pending,targets,n));
    pending[last]=save;
    targets[last]=targets[0];
    assert(idiom_rabi_replace84(pending,targets,n));
    targets[last]=&old[last];
    old[last].ticket++;
    assert(idiom_rabi_replace84(pending,targets,n));
    old[last]=prior[last];
    idiom_rabi_loan loan;
    assert(!idiom_rabi_borrow_exclusive(pending[last],file,&loan));
    assert(idiom_rabi_replace84(pending,targets,n));
    assert(!idiom_rabi_end_loan(loan,file));
    for(size_t i=0;i<n;i++){
        assert(!closed83(original[i])&&!closed83(replacement[i]));
        assert(old[i].ticket==prior[i].ticket);
    }
    if(commit)assert(!idiom_rabi_replace84(pending,targets,n));
    else assert(!idiom_rabi_finish(child));
    for(size_t i=0;i<n;i++){
        assert(closed83(original[i])==commit&&closed83(replacement[i])!=commit);
        assert(!idiom_rabi_get(parent,i,file,&got)&&got.ticket==old[i].ticket);
        int64_t value;
        assert(!idiom_rabi_file_read_byte(got,&value)&&value==(commit?-1:0));
        if(commit)assert(idiom_rabi_release(prior[i],file));
    }
    assert(!idiom_rabi_finish(parent));
    for(size_t i=0;i<n;i++)assert(closed83(original[i])&&closed83(replacement[i]));
}
int main(void){
    for(size_t n=2;n<=32;n++)for(int i=0;i<10;i++)transaction84(n,i%2);
    idiom_cleanup();
    puts("PASS 310 grouped transfers and rollbacks, 1550 failed preflights, widths 2 through 32");
}
