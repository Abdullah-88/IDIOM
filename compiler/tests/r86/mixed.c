#include "idiom_resource_abi_impl.h"
#include <assert.h>
idiom_rabi_status publish86(const idiom_rabi_owner *,idiom_rabi_owner *const *,const idiom_rabi_type *,size_t);
static int fd83(idiom_rabi_owner o){return ((struct idiom_file_resource *)idiom_rabi_resolve(idiom_rabi_current(o.frame),o,IDIOM_RABI_FILE_TYPE)->payload)->fd;}
static int closed83(int fd){return fcntl(fd,F_GETFD)==-1 && errno==EBADF;}
static int closed[2];
static void dispose(void *p){assert(!(*(int*)p)++);}
static void trial(bool commit){
    idiom_rabi_type f=IDIOM_RABI_FILE_TYPE,t[]={f,93,f,93};
    idiom_rabi_frame parent,child;
    idiom_rabi_owner old[2],fresh[2],*dest[]={old,old+1},got;
    closed[0]=closed[1]=0;
    assert(!idiom_rabi_open(t,2,&parent));
    assert(!idiom_rabi_file_open(parent,0,"/dev/zero",old));
    assert(!idiom_rabi_adopt(parent,1,93,closed,dispose,old+1));
    int before=fd83(old[0]);
    idiom_rabi_arg args[]={{old[0],f},{old[1],93}};
    assert(!idiom_rabi_enter_modes(3,parent,args,2,t,4,0,0,&child));
    assert(!idiom_rabi_file_open(child,2,"/dev/null",fresh));
    assert(!idiom_rabi_adopt(child,3,93,closed+1,dispose,fresh+1));
    int after=fd83(fresh[0]);
    t[1]=94;
    assert(publish86(fresh,dest,t,2));
    t[1]=93;
    fresh[1].generation++;
    assert(publish86(fresh,dest,t,2));
    fresh[1].generation--;
    idiom_rabi_loan loan;
    assert(!idiom_rabi_borrow_exclusive(fresh[1],93,&loan));
    assert(publish86(fresh,dest,t,2));
    assert(!idiom_rabi_end_loan(loan,93));
    assert(!closed83(before)&&!closed83(after)&&!closed[0]&&!closed[1]);
    if(commit)assert(!publish86(fresh,dest,t,2));
    else assert(!idiom_rabi_finish(child));
    assert(closed83(before)==commit&&closed83(after)!=commit);
    assert(closed[0]==commit&&closed[1]!=commit);
    for(int i=0;i<2;i++)assert(!idiom_rabi_get(parent,i,t[i],&got)&&got.ticket==old[i].ticket);
    assert(!idiom_rabi_finish(parent));
    assert(closed[0]&&closed[1]&&closed83(before)&&closed83(after));
}
int main(void){trial(false);trial(true);puts("PASS mixed family rollback and commit");}
